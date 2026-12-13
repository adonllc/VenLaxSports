import { lazy, Suspense, useEffect } from "react";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import { AuthProvider } from "./contexts/AuthContext";
import { ThemeProvider } from "./contexts/ThemeContext";
import { SiteSettingsProvider, useSiteSettings } from "./contexts/SiteSettingsContext";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import "./App.css";
import ConsentBanner from "./components/ConsentBanner";
import { initGoogleAnalytics, trackPageView } from "./utils/googleAnalytics";
import { captureAttribution } from "./utils/attribution";
import RouteErrorBoundary from "./components/RouteErrorBoundary";

// Eagerly loaded — always needed on first paint
import Home from "./pages/Home";

// Route-split — loaded only when navigated to
const Auth = lazy(() => import("./pages/Auth"));
const ResetPassword = lazy(() => import("./pages/ResetPassword"));
const Rules = lazy(() => import("./pages/Rules"));
const Handbook = lazy(() => import("./pages/Handbook"));
const Terms = lazy(() => import("./pages/Terms"));
const Waiver = lazy(() => import("./pages/Waiver"));
const Leagues = lazy(() => import("./pages/Leagues"));
const LeagueDetail = lazy(() => import("./pages/LeagueDetail"));
const RoundRobinLeagues = lazy(() => import("./pages/RoundRobinLeagues"));
const RoundRobinDetail = lazy(() => import("./pages/RoundRobinDetail"));
const RoundRobinInvite = lazy(() => import("./pages/RoundRobinInvite"));
const PlayerDashboard = lazy(() => import("./pages/PlayerDashboard"));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard"));
const SportLanding = lazy(() => import("./pages/SportLanding"));
const ScoreReport = lazy(() => import("./pages/ScoreReport"));
const Standings = lazy(() => import("./pages/Standings"));
const PrivacyPolicy = lazy(() => import("./pages/PrivacyPolicy"));
const LeagueSpectator = lazy(() => import("./pages/LeagueSpectator"));
const CityLeaderboard = lazy(() => import("./pages/CityLeaderboard"));
const PublicProfile = lazy(() => import("./pages/PublicProfile"));
const VerifyEmail = lazy(() => import("./pages/VerifyEmail"));
const ProfileSetup = lazy(() => import("./pages/ProfileSetup"));
const JoinFlow = lazy(() => import("./pages/JoinFlow"));
const OAuthCallback = lazy(() => import("./pages/OAuthCallback"));
const DoublesInviteConfirm = lazy(() => import("./pages/DoublesInviteConfirm"));
const Ladders = lazy(() => import("./pages/Ladders"));
const CupDetail = lazy(() => import("./pages/Cups"));
const CupList = lazy(() => import("./pages/Cups").then((m) => ({ default: m.CupList })));
const LadderDetail = lazy(() => import("./pages/LadderDetail"));
const PlayCompete = lazy(() => import("./pages/PlayCompete"));
const CommunityLadderCreate = lazy(() => import("./pages/CommunityLadderCreate"));
const CommunityLadderJoin = lazy(() => import("./pages/CommunityLadderJoin"));
const CommunityLadder = lazy(() => import("./pages/CommunityLadder"));
const Challenges = lazy(() => import("./pages/Challenges"));
const ChallengeInvite = lazy(() => import("./pages/ChallengeInvite"));
const FindOpponent = lazy(() => import("./pages/FindOpponent"));
const OpenChallengeDetail = lazy(() => import("./pages/OpenChallengeDetail"));
const ChallengeDetail = lazy(() => import("./pages/ChallengeDetail"));
const RewardsCredits = lazy(() => import("./pages/RewardsCredits"));
const NotFound = lazy(() => import("./pages/NotFound"));
const About = lazy(() => import("./pages/About"));
const CompareTeamLeagues = lazy(() => import("./pages/CompareTeamLeagues"));
const TennisPickleballLeagues = lazy(() => import("./pages/TennisPickleballLeagues"));
const LeagueMatches = lazy(() => import("./pages/LeagueMatches"));

function PageFallback() {
  return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <div className="w-5 h-5 border-2 border-gray-900 border-t-transparent rounded-full animate-spin" />
    </div>
  );
}

function AppRouter() {
  return (
    <RouteErrorBoundary>
      <Suspense fallback={<PageFallback />}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/auth" element={<Auth />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route path="/sport/:sport" element={<SportLanding />} />
          <Route path="/leagues" element={<Leagues />} />
          <Route path="/leagues/round-robin" element={<RoundRobinLeagues />} />
          <Route path="/leagues/:id" element={<LeagueDetail />} />
          <Route path="/rules" element={<Rules />} />
          <Route path="/handbook" element={<Handbook />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="/waiver" element={<Waiver />} />
          <Route path="/dashboard" element={<PlayerDashboard />} />
          <Route path="/admin" element={<AdminDashboard />} />
          <Route path="/matches/:id/score" element={<ScoreReport />} />
          <Route path="/leagues/:id/standings" element={<Standings />} />
          <Route path="/leagues/:id/my-matches" element={<LeagueMatches />} />
          <Route path="/round-robin/invite/:token" element={<RoundRobinInvite />} />
          <Route path="/round-robin/:id" element={<RoundRobinDetail />} />
          <Route path="/privacy" element={<PrivacyPolicy />} />
          <Route path="/leagues/:id/public" element={<LeagueSpectator />} />
          <Route path="/city/:city/sport/:sport" element={<CityLeaderboard />} />
          <Route path="/players/:id" element={<PublicProfile />} />
          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route path="/profile-setup" element={<ProfileSetup />} />
          <Route path="/join" element={<JoinFlow />} />
          <Route path="/auth/callback" element={<OAuthCallback />} />
          <Route path="/doubles-invite/confirm" element={<DoublesInviteConfirm />} />
          <Route path="/cups" element={<CupList />} />
          <Route path="/cups/:slug" element={<CupDetail />} />
          <Route path="/ladders" element={<Ladders />} />
          <Route path="/ladders/:id" element={<LadderDetail />} />
          <Route path="/play" element={<PlayCompete />} />
          <Route path="/community-ladders/new" element={<CommunityLadderCreate />} />
          <Route path="/community-ladders/join" element={<CommunityLadderJoin />} />
          <Route path="/community-ladders/:id" element={<CommunityLadder />} />
          <Route path="/challenges" element={<Challenges />} />
          <Route path="/challenges/invite" element={<ChallengeInvite />} />
          <Route path="/find-opponent" element={<FindOpponent />} />
          <Route path="/find-opponent/:id" element={<OpenChallengeDetail />} />
          <Route path="/challenges/:id" element={<ChallengeDetail />} />
          <Route path="/rewards" element={<RewardsCredits />} />
          <Route path="/tennis-pickleball-leagues" element={<TennisPickleballLeagues />} />
          <Route path="/about" element={<About />} />
          <Route path="/compare" element={<CompareTeamLeagues />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Suspense>
    </RouteErrorBoundary>
  );
}

function AppShell() {
  const location = useLocation();

  // Capture ?ref= from any page so a referral (a registered user's code) survives until the visitor actually registers.
  useEffect(() => {
    const ref = new URLSearchParams(location.search).get("ref");
    if (ref) localStorage.setItem("pending_ref", ref);
  }, [location.search]);

  // Google Analytics: starts only after consent. A returning visitor who already accepted starts here;
  // a new visitor starts from the banner's Accept button. Either way, every route change is one page view.
  // It waits for the admin's on/off answer (settings.loaded) before it may start.
  const { loaded: settingsLoaded } = useSiteSettings();
  useEffect(() => {
    captureAttribution(location.search, location.pathname); // where did this visitor come from (see utils/attribution.js)
    initGoogleAnalytics();
    trackPageView(location.pathname + location.search);
  }, [location.pathname, location.search, settingsLoaded]);

  return (
    <div className="min-h-screen bg-[var(--vl-bg)] flex flex-col font-body overflow-x-hidden">
      <Navbar />
      <main className="flex-1 w-full overflow-x-hidden">
        <AppRouter />
      </main>
      <Footer />
      <ConsentBanner />
    </div>
  );
}

function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <SiteSettingsProvider>
          <BrowserRouter>
            <AppShell />
          </BrowserRouter>
        </SiteSettingsProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
