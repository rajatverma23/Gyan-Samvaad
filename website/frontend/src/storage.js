// Browsers may refuse storage (private windows, blocked cookies): the page then just forgets.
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
