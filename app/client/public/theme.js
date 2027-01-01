// Before first paint, so a dark theme shows no flash of light.
// A file of its own, so the app can forbid scripts written into the page.
try {
  const saved = localStorage.getItem('theme')
  document.documentElement.dataset.theme = saved || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
} catch {
  document.documentElement.dataset.theme = 'light'
}
