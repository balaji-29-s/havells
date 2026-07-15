import { Sidebar } from "@/components/layout/Sidebar";
import { AskAIPage } from "@/components/pages/AskAIPage";

export default function AskPage() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-hidden">
        <AskAIPage />
      </main>
    </div>
  );
}
