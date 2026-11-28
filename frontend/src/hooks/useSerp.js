import { fetchSerp } from '../api/endpoints'
import { useAsync } from './useAsync'

/** The ranked list a shopper at one store saw for one keyword on one day. */
export function useSerp({ storeId, keyword, day }) {
  return useAsync((signal) => fetchSerp({ storeId, keyword, day }, { signal }),
    [storeId, keyword, day], { enabled: Boolean(storeId && keyword && day) })
}
