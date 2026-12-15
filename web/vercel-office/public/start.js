// Preserve old shared links such as /#writing after the public homepage
// becomes Start. Plain visits and the Start page's own anchors never redirect.
if (['#dashboard', '#office', '#writing'].includes(location.hash)) {
  location.replace('./index.html' + location.hash);
}

// Decorative video is optional. Offscreen, hidden, reduced-motion, and
// data-saving visits do not start playback; image remains the fallback.
const film = document.querySelector('.arrival-film');
const control = document.querySelector('.motion-control');
const hero = document.querySelector('.arrival-hero');
if (film && control && hero && film.canPlayType('video/mp4; codecs="avc1.42E01E"')) {
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const saveData = navigator.connection?.saveData === true;
  let enabled = !reduceMotion.matches && !saveData;
  let inView = false;
  let unavailable = false;
  control.hidden = false;
  function update() {
    control.textContent = enabled ? 'Tạm dừng chuyển động' : 'Bật chuyển động';
    if (!enabled || !inView || document.hidden || unavailable) {
      film.pause();
      return;
    }
    if (!film.hasAttribute('src')) film.src = film.dataset.film;
    film.play().catch(error => {
      if (error.name === 'AbortError' || !enabled) return;
      enabled = false;
      control.textContent = 'Bật chuyển động';
    });
  }
  film.addEventListener('playing', () => hero.classList.add('film-visible'));
  film.addEventListener('error', () => {
    unavailable = true;
    control.hidden = true;
    hero.classList.remove('film-visible');
  });
  control.addEventListener('click', () => {
    enabled = !enabled;
    update();
  });
  document.addEventListener('visibilitychange', update);
  reduceMotion.addEventListener('change', event => {
    if (event.matches) enabled = false;
    update();
  });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting && entry.intersectionRatio >= .15;
      update();
    }, {threshold: .15}).observe(hero);
  } else {
    // Keep the still by default on older browsers; manual playback still works.
    enabled = false;
    inView = true;
  }
  update();
}
