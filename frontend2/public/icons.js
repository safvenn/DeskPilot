'use strict';
const symbols = {
  panel:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M10 4v16"/>',
  menu:'<path d="M3 7h18M3 16h13"/>',
  pen:'<path d="M13 4H6a3 3 0 0 0-3 3v11a3 3 0 0 0 3 3h11a3 3 0 0 0 3-3v-7M10 14l1-4 8-8 3 3-8 8-4 1Z"/>',
  search:'<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
  library:'<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
  book:'<path d="M12 6C9 4 6 4 2 5v14q6-1.8 10 .5 4-2.3 10-.5V5c-4-1-7-1-10 1v13"/>',
  database:'<ellipse cx="12" cy="5.5" rx="8.5" ry="3.5"/><path d="M3.5 5.5v13a8.5 3.5 0 0 0 17 0v-13M3.5 12a8.5 3.5 0 0 0 17 0"/>',
  adduser:'<circle cx="9" cy="7" r="4"/><path d="M2 21v-2q0-4 5-4h4q5 0 5 4v2M19 7v6m-3-3h6"/>',
  user:'<circle cx="12" cy="7.5" r="4"/><path d="M4.5 21q0-6 7.5-6t7.5 6"/>',
  help:'<circle cx="12" cy="12" r="9.5"/><path d="M9.3 9a2.75 2.75 0 1 1 4.2 2.5q-1.5.8-1.5 2.3M12 17h.01"/>',
  down:'<path d="m6 9 6 6 6-6"/>',right:'<path d="m9 6 6 6-6 6"/>',
  arrow:'<path d="M4 12h16m-7-7 7 7-7 7"/>',send:'<path d="M12 20V4m-7 7 7-7 7 7" stroke-width="2.3"/>',
  plus:'<path d="M12 4v16M4 12h16"/>',close:'<path d="M5 5l14 14M5 19 19 5"/>',
  mic:'<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v4"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18M8 15h2m4 0h2"/>',
  support:'<path d="M3 14v-3a9 9 0 0 1 18 0v5q0 5-6 5h-3"/><rect x="3" y="11" width="4.5" height="7" rx="2"/><rect x="16.5" y="11" width="4.5" height="7" rx="2"/>',
  ticket:'<path d="M2 6q0-1 1-1h18q1 0 1 1v4a2 2 0 0 0 0 4v4q0 1-1 1H3q-1 0-1-1v-4a2 2 0 0 0 0-4ZM15 5v2m0 4v2m0 4v2"/>',
  chat:'<path d="M21 11.5a9 9 0 0 1-12.8 8.2L3 21l1.3-5.2A9 9 0 1 1 21 11.5Z"/>',
  audio:'<path d="M3 10v4m4-8v12m5-16v20m5-16v12m4-8v4"/>',
  stop:'<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/>',
  upload:'<path d="M12 15V3m-5 5 5-5 5 5M3 15v3q0 3 3 3h12q3 0 3-3v-3"/>',
  file:'<path d="M5 5q0-3 3-3h6l5 5v12q0 3-3 3H8q-3 0-3-3ZM13 2v6h6M9 12h6m-6 4h5"/>',
  trash:'<path d="M3 6h18m-12 0V3h6v3m-10 0 1 14q0 1 2 1h8q2 0 2-1l1-14M10 10v7m4-7v7"/>',
  refresh:'<path d="M20 9a8.5 8.5 0 1 0 0 6m0-12v6h-6"/>',
  check:'<path d="m4 12 5 5L20 6"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="3"/><path d="M15 5q0-2-2-2H6Q3 3 3 6v7q0 2 2 2"/>',
  eye:'<path d="M2 12q10-15 20 0-10 15-20 0"/><circle cx="12" cy="12" r="3"/>',
  hidden:'<path d="M3 3l18 18M9 5q7-2 13 7l-3 4M5 8l-3 4q6 9 13 7"/>',
  logout:'<path d="M11 3H5Q3 3 3 5v14q0 2 2 2h6m-1-9h11m-5-5 5 5-5 5"/>',
  settings:'<path d="M3 7h4m4 0h10M3 17h10m4 0h4"/><circle cx="9" cy="7" r="2.5"/><circle cx="15" cy="17" r="2.5"/>'
};
function icon(name, size=20) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${symbols[name]}</svg>`;
}
function addIcons(root=document) {
  root.querySelectorAll('[data-icon]').forEach(el => el.outerHTML = icon(el.dataset.icon, el.dataset.size));
}
