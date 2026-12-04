// USE_MOCK=true runs entirely in the browser (localStorage, no backend, no Firebase).
// USE_MOCK=false uses Firebase Authentication and the Flask API at API_BASE.
// MOCK_TODAY pins "today" so the demo data matches the wireframes. It is used ONLY in mock mode and is null in real mode,
// so real mode follows the actual date. Change USE_MOCK only; do not set MOCK_TODAY by hand.
const USE_MOCK = false;
const IS_LOCAL_DEVELOPMENT =
  typeof window !== 'undefined' &&
  (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1');
export const CONFIG = {
  USE_MOCK,
  API_BASE: IS_LOCAL_DEVELOPMENT ? 'http://localhost:5000/api' : '/api',
  MOCK_TODAY: USE_MOCK ? '2026-11-01' : null,
  TOKEN_KEY: 'taim_token',
  USER_KEY: 'taim_user'
};
