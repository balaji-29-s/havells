import { Sidebar } from "@/components/layout/Sidebar";
import { DashboardPage } from "@/components/pages/DashboardPage";

export default function Home() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <DashboardPage />
      </main>
    </div>
  );
}
