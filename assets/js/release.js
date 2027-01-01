/* The hero pill's release number. tools/build.py writes the product's latest release into
   <span data-release="1.0.1">; once per page load this asks GitHub for the latest release and, if it names a
   newer one, shows that number in place. No cookies, no referrer, nothing stored; an error, a rate limit or no
   network leaves the built number as it is. Pages without the pill ask nothing. */
(function () {
  var el = document.querySelector('[data-release]');
  if (!el || !window.fetch) return;
  function key(t) {
    var m = /^v?(\d+(?:\.\d+){0,3})$/.exec(String(t || '').trim());
    return m ? m[1].split('.').map(Number) : null;
  }
  function newer(a, b) {
    for (var i = 0; i < 4; i++) {
      var x = a[i] || 0, y = b[i] || 0;
      if (x !== y) return x > y;
    }
    return false;
  }
  var have = key(el.getAttribute('data-release'));
  if (!have) return;
  fetch('https://api.github.com/repos/peconi/omarkable/releases/latest', { credentials: 'omit', referrerPolicy: 'no-referrer' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (j) {
      var got = j && key(j.tag_name);
      if (got && newer(got, have)) {
        var v = got.join('.');
        el.textContent = v;
        el.setAttribute('data-release', v);
        /* releases.html has no entry for a release newer than the build: the label then opens the page's top */
        var a = el.closest('[data-release-link]');
        if (a) a.setAttribute('href', 'releases.html');
      }
    })
    .catch(function () {});
})();
