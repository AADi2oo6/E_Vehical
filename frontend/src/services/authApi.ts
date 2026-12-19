import { httpClient } from "@/lib/http";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: "admin" | "dispatcher" | "analyst" | "viewer";
  is_active: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: AuthUser;
}

export const authApi = {
  login: async (email: string, password: string) => {
    const { data } = await httpClient.post<TokenResponse>("/auth/login", { email, password });
    window.localStorage.setItem("voltroute_token", data.access_token);
    return data;
  },
  register: async (payload: {
    email: string;
    full_name: string;
    password: string;
    role: AuthUser["role"];
  }) => {
    const { data } = await httpClient.post<AuthUser>("/auth/register", payload);
    return data;
  },
  me: async () => {
    const { data } = await httpClient.get<AuthUser>("/auth/me");
    return data;
  },
  logout: () => {
    window.localStorage.removeItem("voltroute_token");
  },
};
