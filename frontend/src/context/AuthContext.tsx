import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import type { ReactNode } from 'react';
import { apiClient } from '../api/client';
import type { User, StudentProfile, TokenResponse } from '../types';

export interface RegisterPayload {
  email: string;
  password: string;
  role: 'student' | 'admin';
  name?: string;
  registration_number?: string;
  program?: string;
  branch?: string;
  batch?: number;
  cgpa?: number;
  github_username?: string;
}

interface AuthContextType {
  user: User | null;
  studentProfile: StudentProfile | null;
  profileError: string | null;
  token: string | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => void;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [studentProfile, setStudentProfile] = useState<StudentProfile | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [token, setToken] = useState<string | null>(
    localStorage.getItem('access_token')
  );
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const fetchProfile = useCallback(async (currentUser: User) => {
    if (currentUser.role === 'student') {
      try {
        setProfileError(null);
        const res = await apiClient.get<StudentProfile>('/students/me');
        setStudentProfile(res.data);
      } catch (err) {
        console.error('Failed to load student profile:', err);
        setProfileError('Unable to load your student profile. Please try again.');
      }
    } else {
      setProfileError(null);
      setStudentProfile(null);
    }
  }, []);

  const refreshProfile = useCallback(async () => {
    if (user && user.role === 'student') {
      await fetchProfile(user);
    }
  }, [user, fetchProfile]);

  const loadCurrentUser = useCallback(async () => {
    const accessToken = localStorage.getItem('access_token');
    if (!accessToken) {
      setUser(null);
      setStudentProfile(null);
      setIsLoading(false);
      return;
    }

    try {
      const res = await apiClient.get<User>('/auth/me');
      setUser(res.data);
      await fetchProfile(res.data);
    } catch {
      localStorage.removeItem('access_token');
      localStorage.removeItem('refresh_token');
      setUser(null);
      setStudentProfile(null);
      setToken(null);
    } finally {
      setIsLoading(false);
    }
  }, [fetchProfile]);

  useEffect(() => {
    loadCurrentUser();
  }, [loadCurrentUser]);

  const login = async (email: string, password: string): Promise<User> => {
    setIsLoading(true);
    try {
      const tokenRes = await apiClient.post<TokenResponse>('/auth/login', {
        email,
        password,
      });
      const { access_token, refresh_token } = tokenRes.data;

      localStorage.setItem('access_token', access_token);
      localStorage.setItem('refresh_token', refresh_token);
      setToken(access_token);

      const userRes = await apiClient.get<User>('/auth/me');
      setUser(userRes.data);
      await fetchProfile(userRes.data);
      return userRes.data;
    } finally {
      setIsLoading(false);
    }
  };

  const register = async (payload: RegisterPayload): Promise<void> => {
    await apiClient.post('/auth/register', payload);
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    setUser(null);
    setStudentProfile(null);
    setToken(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        studentProfile,
        profileError,
        token,
        isLoading,
        login,
        register,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
