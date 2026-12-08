import Link from "next/link";
import { LoginForm } from "@/components/auth/login-form";
import { panel } from "@/components/settings/styles";

export default function LoginPage() {
  return (
    <main className="mx-auto grid min-h-dvh w-full max-w-md content-center gap-5 p-6">
      <Link href="/" className="text-sm font-semibold text-teal-800">AI Receptionist</Link>
      <section className={panel}>
        <h1 className="mb-5 text-2xl font-semibold">Sign in to your clinic</h1>
        <LoginForm />
      </section>
    </main>
  );
}
