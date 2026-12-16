"use strict";

const search = document.querySelector('#task-search');
search.addEventListener('input', () => {
  const query = search.value.trim().toLowerCase();
  document.querySelectorAll('.task-nav-item').forEach(link => {
    link.hidden = !link.dataset.search.toLowerCase().includes(query);
  });
});

document.querySelectorAll('[data-shift]').forEach(button => {
  button.addEventListener('click', () => {
    const rail = button.closest('.trajectory-header').nextElementSibling;
    const card = rail.querySelector('.step-card');
    rail.scrollBy({left: Number(button.dataset.shift) * ((card?.offsetWidth || 330) + 16), behavior: 'smooth'});
  });
});

const viewer = document.querySelector('#image-viewer');
const viewerStage = document.querySelector('#viewer-stage');
function hydrateImage(image) {
  if (!image.dataset.imageRef) return;
  const source = document.getElementById(image.dataset.imageRef);
  if (source?.getAttribute('src')) image.src = source.getAttribute('src');
}
// Reuse the already embedded original instead of duplicating base64 data in the
// portable report. Defer decoding until a before-action frame is near the viewport.
const beforeImages = document.querySelectorAll('img[data-image-ref]');
if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      hydrateImage(entry.target);
      observer.unobserve(entry.target);
    });
  }, {rootMargin: '800px'});
  beforeImages.forEach(image => observer.observe(image));
} else {
  beforeImages.forEach(hydrateImage);
}

document.querySelector('#show-annotations').addEventListener('change', event => {
  document.body.classList.toggle('annotations-hidden', !event.target.checked);
});

document.addEventListener('click', event => {
  const button = event.target.closest('.zoom-shot');
  if (!button) return;
  const image = button.querySelector('img');
  hydrateImage(image);
  const stage = button.querySelector('.shot-stage').cloneNode(true);
  stage.querySelectorAll('[id]').forEach(element => element.removeAttribute('id'));
  stage.querySelector('img').loading = 'eager';
  viewerStage.replaceChildren(stage);
  document.querySelector('#viewer-caption').textContent = image.alt;
  viewer.showModal();
});
document.querySelector('#close-viewer').addEventListener('click', () => viewer.close());
viewer.addEventListener('click', event => {if (event.target === viewer) viewer.close();});
viewer.addEventListener('close', () => viewerStage.replaceChildren());

function markCurrentTask() {
  const task = location.hash.match(/^#(task-\d+)/)?.[1];
  document.querySelectorAll('.task-nav-item').forEach(link => {
    link.classList.toggle('active', link.hash === '#' + task);
  });
}
window.addEventListener('hashchange', markCurrentTask);
markCurrentTask();
