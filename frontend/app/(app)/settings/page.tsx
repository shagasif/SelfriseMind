"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/services/api";
import { fetchProfile, updateProfile } from "@/services/auth";
import type { AgeGroup, EducationLevel, SupportedLanguage } from "@/types/api";

export default function SettingsPage() {
  const { refreshUser } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [ageGroup, setAgeGroup] = useState<AgeGroup>("18_24");
  const [educationLevel, setEducationLevel] = useState<EducationLevel>("undergraduate");
  const [preferredLanguage, setPreferredLanguage] = useState<SupportedLanguage>("en");
  const [timezone, setTimezone] = useState("Asia/Karachi");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchProfile()
      .then((profile) => {
        if (!active) return;
        setDisplayName(profile.display_name);
        if (profile.age_group) setAgeGroup(profile.age_group);
        if (profile.education_level) setEducationLevel(profile.education_level);
        setPreferredLanguage(profile.preferred_language);
        setTimezone(profile.timezone);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load profile.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSavedMsg(null);
    setSaving(true);

    try {
      await updateProfile({
        display_name: displayName.trim(),
        age_group: ageGroup,
        education_level: educationLevel,
        preferred_language: preferredLanguage,
        timezone: timezone.trim(),
      });
      await refreshUser();
      setSavedMsg("Profile updated successfully.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="text-2xl font-bold text-[#633D55]">Settings &amp; Profile</h1>
        <p className="text-sm text-[#4B3A44] mt-1">
          Update your display name, preferred learning language, and timezone.
        </p>
      </div>

      {error && <Alert tone="error">{error}</Alert>}
      {savedMsg && <Alert tone="success">{savedMsg}</Alert>}

      <Card>
        {loading ? (
          <p className="text-sm text-[#4B3A44]">Loading profile...</p>
        ) : (
          <form onSubmit={handleSave} className="space-y-4">
            <div>
              <label htmlFor="displayName" className="block text-sm font-medium">
                Display Name
              </label>
              <input
                id="displayName"
                type="text"
                required
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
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
                  Preferred Language
                </label>
                <select
                  id="preferredLanguage"
                  value={preferredLanguage}
                  onChange={(e) =>
                    setPreferredLanguage(e.target.value as SupportedLanguage)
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

            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : "Save Profile"}
            </Button>
          </form>
        )}
      </Card>
    </div>
  );
}
