import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import "./App.css";
import { RoomPage } from "./pages/RoomPage";
import { RoomList } from "./pages/RoomList";
import { HotWaterPage } from "./pages/HotWaterPage";
import { createTheme, MantineProvider } from "@mantine/core";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { useEffect } from "react";
import { refreshCache } from "./api";
import { ScheduleView } from "./pages/Schedule";

const queryClient = new QueryClient();
const theme = createTheme({});
const routerBasename = import.meta.env.BASE_URL.replace(/\/$/, "");

function App() {
  useEffect(() => {
    // Refresh cache on initial load
    refreshCache().catch(() => {
      // Silently ignore errors
    });
  }, []);

  return (
    <MantineProvider theme={theme}>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter basename={ routerBasename}>
          <Routes>
            <Route path="/" element={<RoomList />} />
            <Route path="/room/:roomId" element={<RoomPage />} />
            <Route path="/hot-water/:channelId" element={<HotWaterPage />} />
            <Route path="/schedule/:scheduleId" element={<ScheduleView />} />
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>
    </MantineProvider>
  );
}

export default App;
