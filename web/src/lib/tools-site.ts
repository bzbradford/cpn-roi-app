/**
 * The CPN tools site serves this app under /roi/, beside the other tools (docs/plans/11-tools-site.md); it is
 * also served at the root of its own address. One build works at both.
 */
const TOOLS_SITE_PATH = '/roi/'

const onToolsSite = (pathname: string) => pathname.startsWith(TOOLS_SITE_PATH)

/** Whether to show the tools' toolbar: its links work only on the tools site. Always in development, to see it */
export function showsToolbar(pathname: string, dev = false): boolean {
  return dev || onToolsSite(pathname)
}

/** Where the API is, beside the page: under the tools site's path for this app, or at the root */
export function apiPath(pathname: string): string {
  return onToolsSite(pathname) ? `${TOOLS_SITE_PATH}api` : '/api'
}
