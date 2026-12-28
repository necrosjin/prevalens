import { Empty, PageHeader } from "../components/ui";

export function WritingPage() {
  return (
    <div className="page">
      <PageHeader kicker="Studio · Thesis writing" title="Help with thesis writing"
         />
      <Empty title="Not built yet">The data model already keeps citation keys on papers and lets notes attach to anything, so this module can be added without changing what you record now.</Empty>
    </div>
  );
}
