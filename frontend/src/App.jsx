import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Overview from './pages/Overview';
import Funnel from './pages/Funnel';
import Trending from './pages/Trending';
import Engagement from './pages/Engagement';
import TimePatterns from './pages/TimePatterns';
import Channels from './pages/Channels';
import RootCause from './pages/RootCause';
import Videos from './pages/Videos';

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/"            element={<Overview />} />
          <Route path="/funnel"      element={<Funnel />} />
          <Route path="/trending"    element={<Trending />} />
          <Route path="/engagement"  element={<Engagement />} />
          <Route path="/time"        element={<TimePatterns />} />
          <Route path="/channels"    element={<Channels />} />
          <Route path="/rootcause"   element={<RootCause />} />
          <Route path="/videos"      element={<Videos />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
