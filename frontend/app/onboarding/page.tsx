"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/services/api";
import { submitConsents, updateProfile } from "@/services/auth";
import type { AgeGroup, EducationLevel, SupportedLanguage } from "@/types/api";

export default function OnboardingPage() {
  const router = useRouter();
  const { user, loading, refreshUser, logout } = useAuth();

  const [displayNameInput, setDisplayNameInput] = useState<string | null>(null);
  const [ageGroup, setAgeGroup] = useState<AgeGroup>("18_24");
  const [educationLevel, setEducationLevel] = useState<EducationLevel>("undergraduate");
  const [preferredLanguageInput, setPreferredLanguageInput] =
    useState<SupportedLanguage | null>(null);
  const [timezone, setTimezone] = useState("Asia/Karachi");
  const [acceptTerms, setAcceptTerms] = useState(false);
  const [acceptPrivacy, setAcceptPrivacy] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (user.onboarding_completed && user.consents_required.length === 0) {
      router.replace("/dashboard");
    }
  }, [loading, user, router]);

  const displayName = displayNameInput ?? user?.profile?.display_name ?? "";
  const preferredLanguage =
    preferredLanguageInput ??
    ((user?.profile?.preferred_language as SupportedLanguage | undefined) || "en");

  if (loading || !user) {
    return (
      <main className="min-h-screen bg-[#D8C8C0] flex items-center justify-center p-6">
        <div className="rounded-xl bg-white px-6 py-4 text-sm text-[#633D55]">
          Loading onboarding...
        </div>
      </main>
    );
  }

  const needsConsents = user.consents_required.length > 0;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (needsConsents && (!acceptTerms || !acceptPrivacy)) {
      setError("Please accept both the Terms of Use and Privacy Policy to continue.");
      return;
    }

    setSubmitting(true);
    try {
      if (needsConsents) {
        await submitConsents([
          { type: "terms", document_version: "terms-2026-11", granted: true },
          { type: "privacy", document_version: "privacy-2026-11", granted: true },
        ]);
      }

      await updateProfile({
        display_name: displayName.trim() || undefined,
        age_group: ageGroup,
        education_level: educationLevel,
        preferred_language: preferredLanguage,
        timezone: timezone.trim() || "Asia/Karachi",
        complete_onboarding: true,
      });

      await refreshUser();
      router.replace("/dashboard");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Failed to save onboarding details.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#D8C8C0] flex items-center justify-center p-6">
      <Card className="w-full max-w-lg">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#633D55]">
            Welcome to SelfriseMind
          </span>
          <button
            type="button"
            onClick={() => {
              logout();
              router.replace("/login");
            }}
            className="text-xs text-[#4B3A44] hover:underline cursor-pointer"
          >
            Sign out
          </button>
        </div>

        <h1 className="mt-2 text-2xl font-bold text-[#633D55]">
          Complete Your Learning Profile
        </h1>
        <p className="mt-1 text-sm text-[#4B3A44]">
          Tell us how you prefer to learn so your workspace defaults fit you.
        </p>

        {error && (
          <Alert tone="error" className="mt-4">
            {error}
          </Alert>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="displayName" className="block text-sm font-medium">
              Display Name
            </label>
            <input
              id="displayName"
              type="text"
              required
              value={displayName}
              onChange={(e) => setDisplayNameInput(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="ageGroup" className="block text-sm font-medium">
                Age Group
              </label>
              <select
                id="ageGroup"
                value={ageGroup}
                onChange={(e) => setAgeGroup(e.target.value as AgeGroup)}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="under_13">Under 13</option>
                <option value="13_17">13 – 17</option>
                <option value="18_24">18 – 24</option>
                <option value="25_plus">25+</option>
              </select>
            </div>

            <div>
              <label htmlFor="educationLevel" className="block text-sm font-medium">
                Education Level
              </label>
              <select
                id="educationLevel"
                value={educationLevel}
                onChange={(e) => setEducationLevel(e.target.value as EducationLevel)}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="primary">Primary</option>
                <option value="matric">Matric</option>
                <option value="intermediate">Intermediate</option>
                <option value="o_level">O Level</option>
                <option value="a_level">A Level</option>
                <option value="undergraduate">Undergraduate</option>
                <option value="professional">Professional</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="preferredLanguage" className="block text-sm font-medium">
                Preferred Explanation Language
              </label>
              <select
                id="preferredLanguage"
                value={preferredLanguage}
                onChange={(e) =>
                  setPreferredLanguageInput(e.target.value as SupportedLanguage)
                }
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="en">English</option>
                <option value="ur">Urdu (اردو)</option>
                <option value="roman_ur">Roman Urdu</option>
                <option value="ar">Arabic (العربية)</option>
              </select>
            </div>

            <div>
              <label htmlFor="timezone" className="block text-sm font-medium">
                Timezone
              </label>
              <input
                id="timezone"
                type="text"
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              />
            </div>
          </div>

          {needsConsents && (
            <div className="rounded-xl border border-[#D8C8C0] bg-[#F7F3F1] p-4 space-y-2.5 text-sm">
              <p className="font-medium text-[#633D55]">Required Agreements</p>
              <label className="flex items-start gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={acceptTerms}
                  onChange={(e) => setAcceptTerms(e.target.checked)}
                  className="mt-1 accent-[#633D55]"
                />
                <span>I agree to the SelfriseMind Terms of Use (personal prototype).</span>
              </label>
              <label className="flex items-start gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={acceptPrivacy}
                  onChange={(e) => setAcceptPrivacy(e.target.checked)}
                  className="mt-1 accent-[#633D55]"
                />
                <span>I acknowledge the Privacy Policy for my learning profile.</span>
              </label>
            </div>
          )}

          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Saving..." : "Save & Continue to Dashboard"}
          </Button>
        </form>
      </Card>
    </main>
  );
}
