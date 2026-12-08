import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useState,
} from 'react';

const THEME_STORAGE_KEY = 'mp_theme';
const VALID_THEMES = new Set(['dark', 'light']);

const ThemeContext = createContext(null);

function readStoredTheme() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
      if (VALID_THEMES.has(stored)) {
        return stored;
      }
    }
  } catch {
    // Ignore storage access restrictions
  }

  if (typeof document !== 'undefined') {
    const attrTheme = document.documentElement.getAttribute('data-theme');
    if (VALID_THEMES.has(attrTheme)) {
      return attrTheme;
    }
  }

  return 'dark';
}

function applyThemeToDom(nextTheme) {
  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute('data-theme', nextTheme);
  }
}

function persistTheme(nextTheme) {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
    }
  } catch {
    // Ignore storage access restrictions
  }
}

export function ThemeProvider({ children }) {
  const [theme, setThemeState] = useState(() => {
    const initial = readStoredTheme();
    applyThemeToDom(initial);
    return initial;
  });

  useLayoutEffect(() => {
    applyThemeToDom(theme);
    persistTheme(theme);
  }, [theme]);

  useEffect(() => {
    function handleStorage(event) {
      if (event.key === THEME_STORAGE_KEY && VALID_THEMES.has(event.newValue)) {
        applyThemeToDom(event.newValue);
        setThemeState(event.newValue);
      }
    }
    window.addEventListener('storage', handleStorage);
    return () => window.removeEventListener('storage', handleStorage);
  }, []);

  const setTheme = useCallback((nextTheme) => {
    if (VALID_THEMES.has(nextTheme)) {
      applyThemeToDom(nextTheme);
      persistTheme(nextTheme);
      setThemeState(nextTheme);
    }
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeState((prev) => {
      const next = prev === 'dark' ? 'light' : 'dark';
      applyThemeToDom(next);
      persistTheme(next);
      return next;
    });
  }, []);

  return (
    <ThemeContext.Provider
      value={{
        theme,
        isDark: theme === 'dark',
        setTheme,
        toggleTheme,
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    throw new Error('useTheme must be used inside ThemeProvider');
  }
  return ctx;
}
