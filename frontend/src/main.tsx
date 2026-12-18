import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import "./styles.css";
import ProfilePicker from "./pages/ProfilePicker";
import Home from "./pages/Home";
import LessonPage from "./pages/Lesson";
import Playground from "./pages/Playground";
import GuidePage from "./pages/Guide";
import WarmupPage from "./pages/Warmup";
import CertificatePage from "./pages/Certificate";
import AdminPage from "./pages/Admin";
import LessonEditor from "./pages/LessonEditor";
import Toaster from "./components/Toaster";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<ProfilePicker />} />
        <Route path="/p/:pid" element={<Home />} />
        <Route path="/p/:pid/lesson/:lid" element={<LessonPage />} />
        <Route path="/p/:pid/playground" element={<Playground />} />
        <Route path="/p/:pid/guide" element={<GuidePage />} />
        <Route path="/p/:pid/warmup" element={<WarmupPage />} />
        <Route path="/p/:pid/certificate" element={<CertificatePage />} />
        <Route path="/admin" element={<AdminPage tab="learners" />} />
        <Route path="/admin/lessons" element={<AdminPage tab="lessons" />} />
        <Route path="/admin/settings" element={<AdminPage tab="settings" />} />
        <Route path="/admin/lessons/:lid" element={<LessonEditor />} />
        <Route path="*" element={<ProfilePicker />} />
      </Routes>
      <Toaster />
    </BrowserRouter>
  </React.StrictMode>,
);
