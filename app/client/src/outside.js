/**
 * Links to manuscripts open in the device's own browser: the app's window only shows the app.
 * Outside the app (the screen tests) the link is left to work as a plain link.
 */
export function openOutside(event, link) {
  if (!window.__TAURI_INTERNALS__) return
  event.preventDefault()
  import('@tauri-apps/plugin-opener').then(({ openUrl }) => openUrl(link)).catch(() => {})
}
