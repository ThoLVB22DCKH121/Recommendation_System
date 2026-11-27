import { useEffect, useState } from 'react';
import { getJson } from './products/api';

// Ignore stale responses when filters or routes change while a request is in flight.
export function useResource<T>(url: string) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ url: string; data?: T; error?: Error }>({ url: '' });
  useEffect(() => {
    const controller = new AbortController();
    setResult({ url });
    getJson<T>(url, controller.signal).then(
      data => { if (!controller.signal.aborted) setResult({ url, data }); },
      error => { if (!controller.signal.aborted) setResult({ url, error: error instanceof Error ? error : new Error('Không thể tải dữ liệu.') }); },
    );
    return () => controller.abort();
  }, [url, attempt]);
  return {
    data: result.url === url ? result.data : undefined,
    error: result.url === url ? result.error : undefined,
    retry: () => setAttempt(value => value + 1),
  };
}
