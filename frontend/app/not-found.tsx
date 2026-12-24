import Link from "next/link";
import { Sparkles } from "lucide-react";

export default function NotFound() {
  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="max-w-md w-full bg-white rounded-2xl border border-slate-200 shadow-lg p-8 text-center space-y-4">
        <div className="h-12 w-12 rounded-2xl bg-orange-50 text-orange-500 flex items-center justify-center mx-auto">
          <Sparkles className="h-6 w-6" />
        </div>
        <h2 className="text-xl font-bold text-slate-900">Page Not Found</h2>
        <p className="text-sm text-slate-500">
          The page you are looking for does not exist.
        </p>
        <Link
          href="/"
          className="inline-block px-5 py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-white text-sm font-semibold transition"
        >
          Back to Twiggy Genie
        </Link>
      </div>
    </div>
  );
}
