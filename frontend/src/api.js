import axios from 'axios';

const API_BASE = '/api';

const api = axios.create({
    baseURL: API_BASE,
    timeout: 20000,
});

export default api;

// ---- KPI ----
export const fetchKpiOverview = (country) =>
    api.get('/kpi/overview', { params: { country } }).then(r => r.data);

// ---- Categories ----
export const fetchCategoriesSummary = (country, limit = 50) =>
    api.get('/categories/summary', { params: { country, limit } }).then(r => r.data);
export const fetchCategoriesShare = (country, topN = 8) =>
    api.get('/categories/share', { params: { country, top_n: topN } }).then(r => r.data);

// ---- Trending ----
export const fetchTopVideos = (country, category, limit = 10) =>
    api.get('/trending/top-videos', { params: { country, category, limit } }).then(r => r.data);

// ---- Tags ----
export const fetchTopTags = (country, limit = 30) =>
    api.get('/tags/top', { params: { country, limit } }).then(r => r.data);

// ---- Time ----
export const fetchTimeHeatmap = (country) =>
    api.get('/time/heatmap', { params: { country } }).then(r => r.data);
export const fetchWeekdayDist = (country) =>
    api.get('/time/weekday-distribution', { params: { country } }).then(r => r.data);
export const fetchWeekendVsWeekday = (country) =>
    api.get('/time/weekend-vs-weekday', { params: { country } }).then(r => r.data);

// ---- Channels ----
export const fetchTopChannels = (country, limit = 20) =>
    api.get('/channels/top', { params: { country, limit } }).then(r => r.data);
export const fetchChannelScatter = (country, limit = 200) =>
    api.get('/channels/scatter', { params: { country, limit } }).then(r => r.data);

// ---- Engagement ----
export const fetchEngagementDist = (country) =>
    api.get('/engagement/distribution', { params: { country } }).then(r => r.data);
export const fetchEngagementScatter = (country, limit = 2000) =>
    api.get('/engagement/scatter', { params: { country, limit } }).then(r => r.data);
export const fetchCountryComparison = () =>
    api.get('/engagement/country-comparison').then(r => r.data);

// ---- RootCause ----
export const fetchRootcauseSnapshot = () =>
    api.get('/rootcause/snapshot').then(r => r.data);
export const fetchCreatorActivity = () =>
    api.get('/rootcause/creator-activity').then(r => r.data);
export const fetchControversialVideos = () =>
    api.get('/rootcause/controversial-videos').then(r => r.data);
export const fetchSciTechTopVideos = () =>
    api.get('/rootcause/sci-tech-top-videos').then(r => r.data);

// ---- Data tables (paginated) ----
export const fetchVideosPaginated = (params) =>
    api.get('/data/videos', { params }).then(r => r.data);

// ---- Filters ----
export const fetchCountryOptions = () =>
    api.get('/filters/countries').then(r => r.data);
export const fetchCategoryOptions = () =>
    api.get('/filters/categories').then(r => r.data);
export const fetchDateRange = () =>
    api.get('/filters/date-range').then(r => r.data);

// ---- Funnel & Retention ----
export const fetchFunnelOverall = (country) =>
    api.get('/funnel/overall', { params: { country } }).then(r => r.data);
export const fetchFunnelByDimension = (country, dim) =>
    api.get('/funnel/by-dimension', { params: { country, dim } }).then(r => r.data);
export const fetchCreatorCohort = (country) =>
    api.get('/funnel/creator-cohort', { params: { country } }).then(r => r.data);
export const fetchCreatorPareto = (country, limit = 50) =>
    api.get('/funnel/creator-pareto', { params: { country, limit } }).then(r => r.data);
export const fetchVideoLongevity = (country) =>
    api.get('/funnel/video-longevity', { params: { country } }).then(r => r.data);
