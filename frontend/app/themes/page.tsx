import { Sidebar } from "@/components/layout/Sidebar";
import { ThemesPage } from "@/components/pages/ThemesPage";

export default function Themes() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <ThemesPage />
      </main>
    </div>
  );
}
