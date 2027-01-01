// The app's own storage on this device. If it is refused, the app just forgets.
export function load(store, key, fallback) {
  try {
    const value = window[store].getItem(key)
    return value === null ? fallback : JSON.parse(value)
  } catch {
    return fallback
  }
}

export function save(store, key, value) {
  try {
    window[store].setItem(key, JSON.stringify(value))
  } catch {
    // nothing to do
  }
}

export function forget(store, key) {
  try {
    window[store].removeItem(key)
  } catch {
    // nothing to do
  }
}
