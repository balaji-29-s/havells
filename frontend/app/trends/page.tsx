import { Sidebar } from "@/components/layout/Sidebar";
import { TrendsPage } from "@/components/pages/TrendsPage";

export default function Trends() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <TrendsPage />
      </main>
    </div>
  );
}
