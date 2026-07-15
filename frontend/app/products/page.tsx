import { Sidebar } from "@/components/layout/Sidebar";
import { ProductsPage } from "@/components/pages/ProductsPage";

export default function Products() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <ProductsPage />
      </main>
    </div>
  );
}
