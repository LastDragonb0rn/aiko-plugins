// The Android camera opens only web links, so the pairing code for Android is a
// link to this page, and the page's button opens the Aiko app (aisuka M489).
// The code's part after `#` never leaves the phone. It holds the home
// computer's name, addresses and public key, and no access key: the computer
// asks its owner before it lets the phone in.
(() => {
  const WORDS = {
    uk: ['Підключіть цей телефон до Aiko', 'Натисніть кнопку: застосунок Aiko відкриється й попросить домашній комп’ютер впустити цей телефон.', 'Відкрити Aiko', 'Нічого не сталося? Спершу встановіть застосунок Aiko на цей телефон, потім відскануйте код ще раз.', 'Відскануйте код на комп’ютері Aiko: Налаштування → Пристрої → «Підключити телефон».'],
    ru: ['Подключите этот телефон к Aiko', 'Нажмите кнопку: приложение Aiko откроется и попросит домашний компьютер впустить этот телефон.', 'Открыть Aiko', 'Ничего не произошло? Сначала установите приложение Aiko на этот телефон, потом отсканируйте код ещё раз.', 'Отсканируйте код на компьютере Aiko: Настройки → Устройства → «Подключить телефон».'],
    es: ['Conecte este teléfono a Aiko', 'Pulse el botón: la aplicación Aiko se abrirá y pedirá al ordenador de casa que deje entrar a este teléfono.', 'Abrir Aiko', '¿No pasa nada? Instale primero la aplicación Aiko en este teléfono y vuelva a escanear el código.', 'Escanee el código en el ordenador de Aiko: Ajustes → Dispositivos → «Conectar un teléfono».'],
    ja: ['このスマートフォンを Aiko に接続', 'ボタンを押すと Aiko アプリが開き、自宅のパソコンに接続の許可を求めます。', 'Aiko を開く', '何も起こらない場合は、先にこのスマートフォンに Aiko アプリをインストールし、もう一度コードをスキャンしてください。', 'Aiko のパソコンで、設定 → デバイス → 「スマートフォンを接続」のコードをスキャンしてください。'],
  };
  const EMPTY = 'Scan the code on Aiko’s computer: Settings → Devices → «Connect a phone».';
  const $ = (id) => document.getElementById(id);
  const language = (navigator.language || 'en').slice(0, 2);
  const words = WORDS[language];
  if (words) {
    document.documentElement.lang = language;
    ['title', 'lead', 'open', 'note'].forEach((id, i) => { $(id).textContent = words[i]; });
  }
  // Only what a code holds goes into the link; anything else is dropped.
  const given = new URLSearchParams(location.hash.slice(1));
  const link = new URLSearchParams();
  for (const name of ['n', 'u', 'tp', 'tk']) for (const value of given.getAll(name)) link.append(name, value);
  if (!link.has('u')) {
    $('lead').textContent = words ? words[4] : EMPTY;
    $('note').hidden = true;
    return;
  }
  $('open').href = `aiko://pair?${link}`;
  $('open').hidden = false;
})();
