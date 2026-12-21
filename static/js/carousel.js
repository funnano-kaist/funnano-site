/* Home 슬라이드 (기존 설정: 3초 자동 넘김, 점·화살표, 무한 반복, 마우스 올리면 멈춤) + 사진 크게 보기 */
document.querySelectorAll('.wpcp-carousel-section').forEach(function (el) {
  var sw = new Swiper(el, {
    loop: true, speed: 600, spaceBetween: 20, slidesPerView: 1, a11y: true,
    autoplay: { delay: 3000, disableOnInteraction: false },
    pagination: { el: el.querySelector('.swiper-pagination'), clickable: true },
    navigation: { nextEl: el.querySelector('.swiper-button-next'), prevEl: el.querySelector('.swiper-button-prev') }
  });
  /* 옛 플러그인과 같은 방식: 마우스를 올리면 멈추고, 떼면 다시 넘김 */
  el.addEventListener('mouseenter', function () { sw.autoplay.stop(); });
  el.addEventListener('mouseleave', function () { sw.autoplay.start(); });
});
document.addEventListener('click', function (e) {
  var a = e.target.closest('a.wcp-light-box');
  if (!a) return;
  e.preventDefault();
  var o = document.createElement('div');
  o.className = 'lb-overlay';
  var img = document.createElement('img');
  img.src = a.getAttribute('href');
  img.alt = '';
  o.appendChild(img);
  function close() { o.remove(); document.removeEventListener('keydown', onKey); }
  function onKey(ev) { if (ev.key === 'Escape') close(); }
  o.addEventListener('click', close);
  document.addEventListener('keydown', onKey);
  document.body.appendChild(o);
});
