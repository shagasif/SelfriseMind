"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/services/api";
import { registerUser } from "@/services/auth";

export default function RegisterPage() {
  const router = useRouter();
  const { user, loading: authLoading, refreshUser } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && user) {
      router.replace(
        user.onboarding_completed && user.consents_required.length === 0
          ? "/dashboard"
          : "/onboarding"
      );
    }
  }, [authLoading, user, router]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (!displayName.trim()) {
      setError("Please enter your name.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    setSubmitting(true);
    try {
      await registerUser({
        display_name: displayName.trim(),
        email: email.trim(),
        password,
      });
      await refreshUser();
      router.replace("/onboarding");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to create account. Please check that the backend is running.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#D8C8C0] flex items-center justify-center p-6">
      <Card className="w-full max-w-md">
        <Link href="/" className="text-xs font-semibold text-[#633D55] hover:underline">
          ← Back to Home
        </Link>
        <h1 className="mt-3 text-2xl font-bold text-[#633D55]">Create Account</h1>
        <p className="mt-1 text-sm text-[#4B3A44]">
          Start your personalized learning journey.
        </p>

        {error && (
          <Alert tone="error" className="mt-4">
            {error}
          </Alert>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="displayName" className="block text-sm font-medium text-[#2A1B24]">
              Full Name
            </label>
            <input
              id="displayName"
              type="text"
              required
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Ali Khan"
              className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="email" className="block text-sm font-medium text-[#2A1B24]">
              Email Address
            </label>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="ali@example.com"
              className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-[#2A1B24]">
              Password (minimum 8 characters)
            </label>
            <input
              id="password"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
            />
          </div>

          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Creating account..." : "Create Account"}
          </Button>
        </form>

        <p className="mt-5 text-center text-sm text-[#4B3A44]">
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-[#633D55] hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </main>
  );
}
