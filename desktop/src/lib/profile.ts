// The student's profile (who, where, which field), used to word pages for any biology student.
import type { Profile } from "../api/types";
import { useData } from "./hooks";

export function useProfile(): Profile | undefined {
  return useData<Profile>(["profile"], "/api/profile").data;
}

export const mapName = (p?: Profile) => p?.map?.name ?? "Topic map";
export const supervisorName = (p?: Profile) => p?.supervisor || "your supervisor";
export const countryName = (p?: Profile) => p?.country_name || "your country";
export const regionLabel = (p?: Profile) => p?.region_label || "Region";
