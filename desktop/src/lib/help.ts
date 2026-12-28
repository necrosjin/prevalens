import HELP from "../help.json";

export interface PageHelp { title: string; what: string; can: string[]; steps: string[]; know: string[]; ask: string[] }

/** Window event that opens the help panel from anywhere, such as the link under a page title. */
export const OPEN_HELP = "prevalens:help";

/** A page that shows one thing (a topic, a paper, a cell), not a list. */
export const isDetail = (path: string) => path.split("/").filter(Boolean).length > 1;

/** The help for the page at this path: "/papers" is the list, "/papers/" one paper. */
export function helpFor(path: string): PageHelp {
  const pages = HELP as Record<string, PageHelp>;
  return pages[`/${path.split("/").filter(Boolean)[0] ?? ""}${isDetail(path) ? "/" : ""}`] ?? pages["/"];
}
