import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import '../style.css';
import { AdminPage } from './AdminPage';
import { Editor } from './Editor';
import { LibraryPage } from './LibraryPage';
import { ProjectsPage } from './ProjectsPage';
import { SettingsPage } from './SettingsPage';

function useRoute(): string {
  const [route, setRoute] = useState(location.hash.slice(1));
  useEffect(() => {
    const update = () => setRoute(location.hash.slice(1));
    addEventListener('hashchange', update);
    return () => removeEventListener('hashchange', update);
  }, []);
  return route;
}

const PAGES = [
  { route: '', label: 'Projekte', page: ProjectsPage },
  { route: '/effekte', label: 'Effekte', page: LibraryPage },
  { route: '/einstellungen', label: 'Einstellungen', page: SettingsPage },
  { route: '/admin', label: 'Admin', page: AdminPage },
];

function App() {
  const route = useRoute();
  const project = route.match(/^\/projekt\/([\w-]+)$/)?.[1];
  if (project) return <Editor key={project} id={project} />;
  const { page: Page, route: current } = PAGES.find((entry) => entry.route === route) ?? PAGES[0];
  return (
    <div className="pages">
      <header className="topbar">
        <strong className="brand"><img src="/logo.svg" alt="" />ClipWeaver</strong>
        <nav>
          {PAGES.map(({ route: target, label }) => (
            <a key={target} href={`#${target}`} aria-current={target === current ? 'page' : undefined}>{label}</a>
          ))}
        </nav>
      </header>
      <Page />
    </div>
  );
}

createRoot(document.getElementById('app')!).render(<StrictMode><App /></StrictMode>);
