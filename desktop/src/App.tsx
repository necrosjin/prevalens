import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "./components/Layout";
import { applyLook, useData } from "./lib/hooks";
import type { SettingsResponse, SetupInfo } from "./api/types";
import { setCurrency } from "./lib/format";
import { useProfile } from "./lib/profile";
import { SetupPage } from "./pages/Setup";
import { FirstChoice } from "./components/offlineModel";
import { ErrorBox } from "./components/ui";
import { OpportunitiesPage } from "./pages/Opportunities";
import { Dashboard } from "./pages/Dashboard";
import { PlanPage } from "./pages/Plan";
import { DiseaseMap } from "./pages/DiseaseMap";
import { CellPage } from "./pages/Cell";
import { PapersPage } from "./pages/Papers";
import { PaperPage } from "./pages/Paper";
import { EvidenceMapPage } from "./pages/EvidenceMap";
import { LensesPage } from "./pages/Lenses";
import { SearchesPage } from "./pages/Searches";
import { TopicsPage } from "./pages/Topics";
import { TopicPage } from "./pages/Topic";
import { ComparePage } from "./pages/Compare";
import { RankingPage } from "./pages/Ranking";
import { SupervisorPage } from "./pages/Supervisor";
import { DecisionsPage } from "./pages/Decisions";
import { SettingsPage } from "./pages/Settings";
import { DataPage } from "./pages/Data";
import { WritingPage } from "./pages/Writing";

export function App() {
  const setup = useData<SetupInfo>(["setup"], "/api/setup");
  if (setup.error) return <div className="page"><ErrorBox error={setup.error} /></div>;
  if (setup.data && !setup.data.set_up) return <><SetupPage info={setup.data} /><FirstChoice /></>;
  if (!setup.data) return <SetupPage info={undefined} />;
  return <><Studio setup={setup} /><FirstChoice /></>;
}

function Studio({ setup }: { setup: { data?: SetupInfo } }) {
  const { data: settings } = useData<SettingsResponse>(["settings"], "/api/settings");
  useEffect(() => { applyLook(settings?.values.ui); }, [settings?.values.ui]);
  const profile = useProfile();
  setCurrency(profile?.currency ?? "");
  const { pathname } = useLocation();
  useEffect(() => { document.querySelector(".main")?.scrollTo(0, 0); }, [pathname]);
  if (!profile) return null;
  // A field without a map, lenses or evidence map: an old link to one of those pages opens the Overview.
  const guided = (page: React.ReactElement) => (profile.plain ? <Navigate to="/" replace /> : page);
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/plan" element={<PlanPage />} />
        <Route path="/map" element={guided(<DiseaseMap />)} />
        <Route path="/map/:code" element={guided(<CellPage />)} />
        <Route path="/papers" element={<PapersPage />} />
        <Route path="/papers/:code" element={<PaperPage />} />
        <Route path="/searches" element={<SearchesPage />} />
        <Route path="/evidence-map" element={guided(<EvidenceMapPage />)} />
        <Route path="/lenses" element={guided(<LensesPage />)} />
        <Route path="/topics" element={<TopicsPage />} />
        <Route path="/topics/:code" element={<TopicPage />} />
        <Route path="/compare" element={<ComparePage />} />
        <Route path="/ranking" element={<RankingPage />} />
        <Route path="/opportunities" element={<OpportunitiesPage />} />
        <Route path="/supervisor" element={<SupervisorPage />} />
        <Route path="/decisions" element={<DecisionsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        {setup.data?.features?.data_page && <Route path="/data" element={<DataPage />} />}
        <Route path="/writing" element={<WritingPage />} />
        <Route path="*" element={<Dashboard />} />
      </Routes>
    </Layout>
  );
}
