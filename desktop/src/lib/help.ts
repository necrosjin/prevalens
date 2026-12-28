import HELP from "../help.json";

/** Help for a tab or a section of a page. */
export interface HelpPart { what: string; can: string[]; steps?: string[]; know: string[]; ask: string[] }
export interface PageHelp extends HelpPart { title: string; parts?: Record<string, HelpPart> }

const OPEN_HELP = "prevalens:help";

/** The tab that is open on the page, if it has tabs: the help button opens the help for it. */
export const openTab: { name: string | null } = { name: null };

/** Opens the help panel from anywhere: for a tab or section by its name, for the whole page with "", else for the open tab. */
export const showHelp = (part?: string) => window.dispatchEvent(new CustomEvent(OPEN_HELP, { detail: part ?? openTab.name ?? "" }));
export function onShowHelp(show: (part: string) => void) {
  const listen = (e: Event) => show((e as CustomEvent<string>).detail);
  window.addEventListener(OPEN_HELP, listen);
  return () => window.removeEventListener(OPEN_HELP, listen);
}

/** A page that shows one thing (a topic, a paper, a cell), not a list. */
export const isDetail = (path: string) => path.split("/").filter(Boolean).length > 1;

/** The help for the page at this path: "/papers" is the list, "/papers/" one paper. */
export function helpFor(path: string): PageHelp {
  const pages = HELP as Record<string, PageHelp>;
  return pages[`/${path.split("/").filter(Boolean)[0] ?? ""}${isDetail(path) ? "/" : ""}`] ?? pages["/"];
}
