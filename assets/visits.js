// Visit counter (Cloudflare Web Analytics) for jaideeprao.com and the sites under it.
// A copy of this project on any other address counts nothing.
// Open any of these sites with ?count=off to stop counting one browser on all of them. ?count=on starts it again.
(() => {
  const HOME = 'jaideeprao.com';
  const TOKEN = '215510b4f3c44b65bd6ff326b02c1e89'; // Public: it only says which site is being counted.
  if (location.hostname !== HOME && !location.hostname.endsWith('.' + HOME)) return;

  const isOff = () => document.cookie.split('; ').includes('visit-count=off');
  const setOff = off => {
    document.cookie = `visit-count=off; domain=${HOME}; path=/; max-age=${off ? 34560000 : 0}; samesite=lax; secure`;
  };
  const choice = new URLSearchParams(location.search).get('count');

  // The first version kept the choice for jaideeprao.com alone. Carry it over to all sites.
  try {
    if (localStorage.getItem('visit-count-off')) {
      if (choice !== 'on') setOff(true);
      localStorage.removeItem('visit-count-off');
    }
  } catch {}

  if (choice === 'off' || choice === 'on') {
    setOff(choice === 'off');
    const saved = isOff() === (choice === 'off');
    // Take the choice out of the address, so reloading or sharing the page does not repeat it.
    const url = new URL(location.href);
    url.searchParams.delete('count');
    history.replaceState(history.state, '', url);
    tell(!saved ? 'This browser cannot save the setting. Your visits are still counted.'
      : choice === 'off' ? 'Your visits in this browser are no longer counted.'
      : 'Your visits in this browser are counted again.');
    return;
  }

  if (isOff()) {
    setOff(true); // Keeps the choice from running out while the browser is in use.
    return;
  }

  const beacon = document.createElement('script');
  beacon.type = 'module';
  beacon.src = 'https://static.cloudflareinsights.com/beacon.min.js';
  // spa: false gives one count per page opened. Moving between its sections adds none.
  beacon.dataset.cfBeacon = JSON.stringify({ token: TOKEN, spa: false });
  document.body.append(beacon);

  function tell(text) {
    const note = document.createElement('p');
    note.setAttribute('role', 'status');
    note.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:2147483647;'
      + 'box-sizing:border-box;width:max-content;max-width:min(90vw,440px);margin:0;padding:14px 20px;border-radius:12px;'
      + 'background:#281a20;color:#fff;font:500 16px/1.45 PulseText,system-ui,sans-serif;text-align:center;'
      + 'box-shadow:0 10px 32px rgba(40,26,32,.35)';
    document.body.append(note);
    requestAnimationFrame(() => { note.textContent = text; });
    setTimeout(() => note.remove(), 8000);
  }
})();
