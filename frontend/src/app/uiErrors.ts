export function errorMessage(error: unknown): string {
  if (error instanceof DOMException && error.name === 'TimeoutError') return 'Request timed out; the result may be unknown. Refresh before retrying.'
  return error instanceof Error ? error.message : String(error)
}

