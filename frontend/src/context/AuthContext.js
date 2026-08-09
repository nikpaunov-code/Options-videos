import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null); // null = checking, false = logged out, object = logged in

  useEffect(() => {
    if ((window.location.hash || "").includes("session_id=")) return; // OAuth callback handles it
    const token = localStorage.getItem("od_token");
    api.get("/auth/me")
      .then((r) => setUser(r.data))
      .catch(() => { if (token) localStorage.removeItem("od_token"); setUser(false); });
  }, []);

  const finishAuth = (data) => {
    localStorage.setItem("od_token", data.access_token);
    setUser(data.user);
  };

  const logout = () => {
    localStorage.removeItem("od_token");
    setUser(false);
  };

  return (
    <AuthContext.Provider value={{ user, setUser, finishAuth, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
