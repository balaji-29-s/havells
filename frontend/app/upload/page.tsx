import { Sidebar } from "@/components/layout/Sidebar";
import { UploadPage } from "@/components/pages/UploadPage";

export default function Page() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <UploadPage />
      </main>
    </div>
  );
}
