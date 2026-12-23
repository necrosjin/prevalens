// The student's profile (who, where, which field), used to word pages for any biology student.
import type { Profile } from "../api/types";
import { useData } from "./hooks";

export function useProfile(): Profile | undefined {
  return useData<Profile>(["profile"], "/api/profile").data;
}

/** Shown wherever the method check would be, for a field that has none (profile.plain). */
export const METHOD_NOT_CHECKED = "Your method is not checked. Ask your supervisor.";

export const mapName = (p?: Profile) => p?.map?.name ?? "Topic map";
export const supervisorName = (p?: Profile) => p?.supervisor || "your supervisor";
export const countryName = (p?: Profile) => p?.country_name || "your country";
export const regionLabel = (p?: Profile) => p?.region_label || "Region";
