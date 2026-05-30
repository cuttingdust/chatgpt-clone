export type UserRole = "super_admin" | "admin" | "user";

export interface User {
  id: string;
  email: string;
  role: UserRole;
  avatar_url?: string | null;
}

export interface AuthTokens {
  accessToken: string;
  refreshToken: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
}
