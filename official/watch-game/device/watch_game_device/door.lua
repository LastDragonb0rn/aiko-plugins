-- The way in to our copy of OBS (see obs.py). OBS's own door, obs-websocket,
-- listens on every network of the PC, and Windows then asks the person about
-- the firewall. So OBS opens no port: this script calls the app, on this PC
-- alone, and hands its questions to obs-websocket inside the process.
--
-- In:  <id> TAB <request> TAB <its data as JSON> LF
-- Out: <id> TAB <status> TAB <length> LF <the answer as JSON>
-- The first line out is the token this start of OBS was given.
--
-- It also hands the front back. OBS has no window to see, yet when nobody has
-- touched the keys for a while Windows lets its hidden one take the front from
-- the game, which then hears no keys. Only the program in front may give the
-- front away, so it is done here and not in the app.

local ffi = require("ffi")
local obs = obslua
local windows = ffi.os == "Windows"
local port, token, front = 0, "", 0

ffi.cdef([[
typedef struct { uint8_t *stack; size_t size; size_t capacity; bool fixed; } aiko_calldata;
typedef struct { unsigned int status; char *comment; char *data; } aiko_answer;
typedef struct { uint16_t family; uint16_t port; uint32_t address; uint8_t zero[8]; } aiko_address;
void *obs_get_proc_handler(void);
bool proc_handler_call(void *handler, const char *name, aiko_calldata *params);
bool calldata_get_data(const aiko_calldata *data, const char *name, void *out, size_t size);
void calldata_set_data(aiko_calldata *data, const char *name, const void *in, size_t size);
void bfree(void *ptr);
]])
if windows then
  ffi.cdef([[
  uintptr_t socket(int family, int type, int protocol);
  int connect(uintptr_t s, const aiko_address *name, int size);
  int send(uintptr_t s, const char *data, int size, int flags);
  int recv(uintptr_t s, char *data, int size, int flags);
  int closesocket(uintptr_t s);
  int ioctlsocket(uintptr_t s, unsigned long what, unsigned long *value);
  int WSAStartup(uint16_t version, void *data);
  int WSAGetLastError(void);
  uintptr_t GetForegroundWindow(void);
  unsigned long GetWindowThreadProcessId(uintptr_t window, unsigned long *process);
  unsigned long GetCurrentProcessId(void);
  int IsWindow(uintptr_t window);
  int IsWindowVisible(uintptr_t window);
  int IsIconic(uintptr_t window);
  int ShowWindowAsync(uintptr_t window, int how);
  int SetForegroundWindow(uintptr_t window);
  ]])
else
  ffi.cdef([[
  int socket(int family, int type, int protocol);
  int connect(int s, const aiko_address *name, int size);
  intptr_t send(int s, const char *data, size_t size, int flags);
  intptr_t recv(int s, char *data, size_t size, int flags);
  int close(int s);
  int fcntl(int s, int what, ...);
  ]])
end
local net = windows and ffi.load("ws2_32") or ffi.C
local core = windows and ffi.load("obs") or ffi.load("libobs.so.0")

local user32 = windows and ffi.load("user32")

local link, inbox, outbox = nil, "", ""
local buffer = ffi.new("char[65536]")

local function hang_up()
  if link then
    if windows then net.closesocket(link) else net.close(link) end
  end
  link = nil
end

-- Nothing there yet, which is no error on a socket that does not wait.
local function not_now()
  if windows then return net.WSAGetLastError() == 10035 end
  return ffi.errno() == 11
end

local function call_the_app()
  if windows then net.WSAStartup(0x0202, ffi.new("uint8_t[1024]")) end
  local made = net.socket(2, 1, 6)
  local to = ffi.new("aiko_address")
  to.family = 2
  to.port = bit.bor(bit.lshift(bit.band(port, 255), 8), bit.rshift(port, 8))
  to.address = 0x0100007F -- 127.0.0.1
  link = made
  if net.connect(made, to, ffi.sizeof(to)) ~= 0 then
    hang_up()
    return
  end
  if windows then
    net.ioctlsocket(made, 0x8004667E, ffi.new("unsigned long[1]", 1))
  else
    net.fcntl(made, 4, ffi.cast("int", 2048))
  end
  outbox = token .. "\n"
end

local function pointer(data, name)
  local out = ffi.new("void *[1]")
  if core.calldata_get_data(data, name, out, ffi.sizeof("void *")) then return out[0] end
  return nil
end

local function set_text(data, name, text) core.calldata_set_data(data, name, text, #text + 1) end

-- One request of obs-websocket, with no socket of its own.
local function ask(kind, body)
  local data = ffi.new("aiko_calldata")
  local found = core.proc_handler_call(core.obs_get_proc_handler(), "obs_websocket_api_get_ph", data)
  local handler = found and pointer(data, "ph") or nil
  core.bfree(data.stack)
  if handler == nil then return 0, "" end
  data = ffi.new("aiko_calldata")
  set_text(data, "request_type", kind)
  set_text(data, "request_data", body)
  local answer = nil
  if core.proc_handler_call(handler, "call_request", data) then answer = pointer(data, "response") end
  core.bfree(data.stack)
  if answer == nil then return 0, "" end
  answer = ffi.cast("aiko_answer *", answer)
  local status = tonumber(answer.status)
  local text = answer.data ~= nil and ffi.string(answer.data) or ""
  if text == "" and answer.comment ~= nil then text = ffi.string(answer.comment) end
  core.bfree(answer.comment)
  core.bfree(answer.data)
  core.bfree(answer)
  return status, text
end

local function push()
  while link and #outbox > 0 do
    local sent = tonumber(net.send(link, outbox, #outbox, windows and 0 or 0x4000))
    if sent > 0 then
      outbox = outbox:sub(sent + 1)
    elseif not_now() then
      return
    else
      hang_up()
    end
  end
end

local function hand_the_front_back()
  local now = user32.GetForegroundWindow()
  if now == 0 then return end
  local owner = ffi.new("unsigned long[1]")
  user32.GetWindowThreadProcessId(now, owner)
  if owner[0] ~= ffi.C.GetCurrentProcessId() then
    front = now
  elseif user32.IsWindowVisible(now) == 0 and front ~= 0 and user32.IsWindow(front) ~= 0 then
    -- A game on the full screen goes to the taskbar when it loses the front.
    if user32.IsIconic(front) ~= 0 then user32.ShowWindowAsync(front, 9) end
    user32.SetForegroundWindow(front)
  end
end

local function step()
  if windows then hand_the_front_back() end
  if not link then return end
  push()
  while link do
    local got = tonumber(net.recv(link, buffer, 65536, 0))
    if got > 0 then
      inbox = inbox .. ffi.string(buffer, got)
    elseif got < 0 and not_now() then
      break
    else
      hang_up() -- the app is gone
    end
  end
  while link do
    local line, rest = inbox:match("^([^\n]*)\n(.*)$")
    if not line then break end
    inbox = rest
    local id, kind, body = line:match("^(%d+)\t(%w+)\t(.*)$")
    if id then
      local status, text = ask(kind, body)
      outbox = outbox .. id .. "\t" .. status .. "\t" .. #text .. "\n" .. text
      push()
    end
  end
end

function script_load(settings)
  port = obs.obs_data_get_int(settings, "port")
  token = obs.obs_data_get_string(settings, "token")
  front = ffi.new("uintptr_t", obs.obs_data_get_int(settings, "front"))
  call_the_app()
  obs.timer_add(step, 20)
end

function script_unload() hang_up() end
