import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { ChitraguptProvider } from "./features/chitragupt/ChitraguptProvider";
import { LanguageProvider } from "./i18n/translations";
import { ApprovalsPage } from "./pages/ApprovalsPage";
import { CommandCentrePage } from "./pages/CommandCentrePage";
import { LandingPage } from "./pages/LandingPage";
import { PlanTripPage } from "./pages/PlanTripPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <LanguageProvider>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <ChitraguptProvider>
            <Routes>
              <Route element={<AppShell />}>
                <Route path="/" element={<LandingPage />} />
                <Route path="/plan" element={<PlanTripPage />} />
                <Route path="/trips/:tripId" element={<CommandCentrePage section="itinerary" />} />
                <Route path="/trips/:tripId/itinerary" element={<CommandCentrePage section="itinerary" />} />
                <Route path="/trips/:tripId/mobility" element={<CommandCentrePage section="mobility" />} />
                <Route path="/trips/:tripId/routes" element={<CommandCentrePage section="routes" />} />
                <Route path="/trips/:tripId/assistant" element={<CommandCentrePage section="assistant" />} />
                <Route path="/trips/:tripId/approvals" element={<ApprovalsPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </ChitraguptProvider>
        </BrowserRouter>
      </QueryClientProvider>
    </LanguageProvider>
  );
}

export default App;
