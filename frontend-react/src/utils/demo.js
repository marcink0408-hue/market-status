/** Pomocniki dla trybu demo (czyste funkcje, łatwe do przetestowania). */

export function isDemoUrl(search) {
  if (search == null) {
    if (typeof location !== 'undefined') search = location.search;
    else return false;
  }
  return /(?:^|[&?])demo=1(?:&|$)/.test(search);
}

/** Czy sygnały mają być trwałe w localStorage. W trybie demo: nigdy. */
export function shouldPersistToLocalStorage(demo) {
  return !demo;
}
