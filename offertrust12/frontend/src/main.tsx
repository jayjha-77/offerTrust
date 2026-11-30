import React from "react";
import ReactDOM from "react-dom/client";
import {
  BrowserRouter,
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import axios from "axios";
import {
  BriefcaseBusiness,
  Building2,
  CircleUserRound,
  Compass,
  LogOut,
  Newspaper,
  Settings,
  ShieldCheck,
  Users,
} from "lucide-react";
import "./styles.css";

const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";
const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
});

type VerificationStatus = "not_submitted" | "pending" | "in_review" | "verified" | "rejected" | "needs_information" | "expired";
type OfferEmploymentStatus = "offered" | "accepted" | "declined" | "withdrawn" | "joined";
type ApplicationStatus = "applied" | "under_review" | "shortlisted" | "selected" | "rejected" | "withdrawn";

interface OfferSummary {
  id: string;
  offer_number: string;
  job_title: string;
  currency: string;
  ctc: string | number;
  verification_status: VerificationStatus;
  employment_status: OfferEmploymentStatus;
  is_duplicate_flagged: boolean;
}

interface JobSummary {
  id: string;
  title: string;
  description: string;
  location: string | null;
  employment_type: "full_time" | "part_time" | "internship" | "contract" | "freelance";
  salary_min: string | number | null;
  salary_max: string | number | null;
  currency: string;
}

interface ApplicationSummary {
  id: string;
  job_id: string;
  candidate_id: string;
  status: ApplicationStatus;
  submitted_at: string;
}

interface CurrentUserSummary {
  id: string;
  full_name: string | null;
  roles: string[];
  account_status: string;
}

interface RecruiterJobSummary extends JobSummary {
  status: "draft" | "published" | "paused" | "closed";
}

interface NotificationSummary {
  id: string;
  title: string;
  message: string;
  is_read: boolean;
}

interface ConsentRequestSummary {
  id: string;
  candidate_id: string;
  requested_fields: string[];
  purpose: string | null;
  status: "pending" | "approved" | "rejected" | "revoked" | "expired";
}

interface DirectoryPerson {
  user_id: string;
  full_name: string;
  role: "candidate" | "recruiter";
  headline?: string;
  organization?: string;
  college_name?: string;
  location?: string;
  avatar_url?: string;
  is_demo: boolean;
  interests?: string[];
  languages?: string[];
  tool_stack?: string[];
}

interface DirectoryOrganization {
  id: string;
  display_name: string;
  verification_status: string;
  logo_url?: string | null;
  industry?: string | null;
  description?: string | null;
  country?: string | null;
  is_demo: boolean;
}

interface PublicOrganizationSummary extends DirectoryOrganization {
  website: string | null;
  address: string | null;
}

interface OrganizationSummary {
  id: string;
  legal_name: string;
  display_name: string;
  website: string | null;
  industry: string | null;
  description: string | null;
  country: string | null;
  address: string | null;
  verification_status: VerificationStatus;
  logo_url?: string | null;
}

interface OrganizationFormData {
  legal_name: string;
  display_name: string;
  website: string;
  industry: string;
  description: string;
  country: string;
  address: string;
  verification_status?: string;
  logo_url?: string | null;
}

function organizationFormData(organization: OrganizationSummary): OrganizationFormData {
  return {
    legal_name: organization.legal_name,
    display_name: organization.display_name,
    website: organization.website || "",
    industry: organization.industry || "",
    description: organization.description || "",
    country: organization.country || "",
    address: organization.address || "",
    verification_status: organization.verification_status,
    logo_url: organization.logo_url,
  };
}

function useDebouncedValue<T>(value: T, delay = 250): T {
  const [debouncedValue, setDebouncedValue] = React.useState(value);
  React.useEffect(() => {
    const timeout = window.setTimeout(() => setDebouncedValue(value), delay);
    return () => window.clearTimeout(timeout);
  }, [value, delay]);
  return debouncedValue;
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("offertrust_access");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const request = error.config as (typeof error.config & { _retry?: boolean }) | undefined;
    if (
      error.response?.status === 401
      && request
      && !request._retry
      && Boolean(localStorage.getItem("offertrust_access"))
      && !request.url?.includes("/auth/login")
      && !request.url?.includes("/auth/refresh")
    ) {
      request._retry = true;
      try {
        const { data } = await api.post("/auth/refresh");
        localStorage.setItem("offertrust_access", data.access_token);
        request.headers.Authorization = `Bearer ${data.access_token}`;
        return api.request(request);
      } catch {
        localStorage.removeItem("offertrust_access");
      }
    }
    if (error.response?.status === 401 && request?._retry) {
      localStorage.removeItem("offertrust_access");
    }
    return Promise.reject(error);
  },
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: (failureCount, error) => {
        if (axios.isAxiosError(error) && (!error.response || error.response.status < 500)) {
          return false;
        }
        return failureCount < 2;
      },
    },
  },
});

function apiError(error: unknown, fallback: string) {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as
      | { error?: { message?: string; details?: Array<{ message?: string }> }; detail?: string }
      | undefined;
    return data?.error?.message
      || data?.error?.details?.[0]?.message
      || data?.detail
      || fallback;
  }
  return fallback;
}

function mediaUrl(url?: string | null) {
  return url ? new URL(url, API_BASE_URL).href : undefined;
}

function safeExternalUrl(value?: string | null) {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : undefined;
  } catch {
    return undefined;
  }
}

function Avatar({ name, src, size = "medium" }: { name: string; src?: string | null; size?: "small" | "medium" | "large" }) {
  const initials = name.trim().split(/\s+/).slice(0, 2).map((part) => part[0] || "").join("").toUpperCase();
  return (
    <span className={`avatar avatar-${size}`} aria-label={`${name}'s profile photo`}>
      {src
        ? <img src={mediaUrl(src)} alt="" />
        : <span aria-hidden="true">{initials || "OT"}</span>}
    </span>
  );
}

function Layout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate();
  const authenticated = Boolean(localStorage.getItem("offertrust_access"));
  const meQuery = useQuery({
    queryKey: ["me"],
    queryFn: async () => (await api.get("/auth/me")).data,
    enabled: authenticated,
  });
  const canManageOrganization = meQuery.data?.roles?.some(
    (role: string) => role === "recruiter" || role === "admin",
  );
  function logout() {
    api.post("/auth/logout").catch(() => undefined).finally(() => {
      localStorage.removeItem("offertrust_access");
      queryClient.clear();
      navigate("/login");
    });
  }
  return (
    <div className="app">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="nav">
        <Link className="brand" to="/"><ShieldCheck size={22} /> OfferTrust</Link>
        <nav className="primary-nav" aria-label="Main navigation">
          <NavLink to="/discover"><Compass size={17} />Discover</NavLink>
          <NavLink to="/jobs"><BriefcaseBusiness size={17} />Jobs</NavLink>
          {authenticated && <NavLink to="/updates"><Newspaper size={17} />Updates</NavLink>}
          <NavLink to="/offers"><ShieldCheck size={17} />Offers</NavLink>
        </nav>
        <nav className="account-nav" aria-label="Account navigation">
          {authenticated && <NavLink to="/profile"><CircleUserRound size={17} />Profile</NavLink>}
          {authenticated && <NavLink to="/dashboard">Dashboard</NavLink>}
          {authenticated && <NavLink to="/settings"><Settings size={17} />Settings</NavLink>}
          {authenticated && canManageOrganization && <NavLink to="/organizations/manage"><Building2 size={17} />Organization</NavLink>}
          {authenticated
            ? <button className="nav-button" onClick={logout}><LogOut size={17} />Sign out</button>
            : <><NavLink to="/login">Sign in</NavLink><Link className="button nav-join" to="/register">Join</Link></>}
        </nav>
      </header>
      <main id="main-content" tabIndex={-1}>{children}</main>
    </div>
  );
}

function Home() {
  return (
    <Layout>
      <section className="hero">
        <div>
          <span className="eyebrow">Recruitment, with proof</span>
          <h1>Discover opportunities. Verify every offer.</h1>
          <p>OfferTrust connects candidates and recruiters while protecting compensation and evidence data.</p>
          <div className="actions"><Link className="button" to="/jobs">Explore jobs</Link><Link className="button secondary" to="/register">Create account</Link></div>
        </div>
        <div className="feature-grid">
          <article><BriefcaseBusiness /><h3>Verified jobs</h3><p>Transparent roles from reviewed organizations.</p></article>
          <article><ShieldCheck /><h3>Offer verification</h3><p>Evidence-backed offer authentication.</p></article>
          <article><Users /><h3>Consent-led privacy</h3><p>Compensation shared only with approval.</p></article>
        </div>
      </section>
    </Layout>
  );
}

function Jobs() {
  const [search, setSearch] = React.useState("");
  const [location, setLocation] = React.useState("");
  const [employmentType, setEmploymentType] = React.useState("");
  const [applyingId, setApplyingId] = React.useState("");
  const [applicationMessage, setApplicationMessage] = React.useState("");
  const debouncedSearch = useDebouncedValue(search);
  const debouncedLocation = useDebouncedValue(location);
  const { data, isLoading, error } = useQuery<{ items: JobSummary[] }>({
    queryKey: ["jobs"],
    queryFn: async () => (await api.get("/jobs")).data,
  });
  const applicationsQuery = useQuery<ApplicationSummary[]>({
    queryKey: ["my-applications"],
    queryFn: async () => (await api.get("/applications/mine")).data,
    enabled: Boolean(localStorage.getItem("offertrust_access")),
  });
  const appliedJobIds = React.useMemo(
    () => new Set((applicationsQuery.data || []).map((application) => application.job_id)),
    [applicationsQuery.data],
  );
  const visibleJobs = React.useMemo(() => {
    const normalizedSearch = debouncedSearch.trim().toLowerCase();
    const normalizedLocation = debouncedLocation.trim().toLowerCase();
    return (data?.items || []).filter((job) => {
      const matchesSearch = !normalizedSearch
        || `${job.title} ${job.description}`.toLowerCase().includes(normalizedSearch);
      const matchesLocation = !normalizedLocation
        || (job.location || "").toLowerCase().includes(normalizedLocation);
      const matchesType = !employmentType || job.employment_type === employmentType;
      return matchesSearch && matchesLocation && matchesType;
    });
  }, [data, debouncedSearch, debouncedLocation, employmentType]);
  async function apply(jobId: string) {
    setApplicationMessage("");
    setApplyingId(jobId);
    try {
      await api.post(`/applications/jobs/${jobId}`, {});
      await applicationsQuery.refetch();
      setApplicationMessage("Application submitted.");
    } catch (applyError: unknown) {
      setApplicationMessage(apiError(applyError, "Unable to submit this application."));
    } finally {
      setApplyingId("");
    }
  }
  return (
    <Layout>
      <section className="page jobs-page">
        <div className="jobs-heading"><div><span className="eyebrow">Job discovery</span><h1>Find your next opportunity</h1></div><Link className="button secondary" to="/profile">Improve your profile</Link></div>
        <div className="job-search">
          <label>Job title or keywords<input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Backend developer" /></label>
          <label>Location<input value={location} onChange={(event) => setLocation(event.target.value)} placeholder="Remote or city" /></label>
          <label>Job type<select value={employmentType} onChange={(event) => setEmploymentType(event.target.value)}><option value="">All types</option><option value="full_time">Full time</option><option value="part_time">Part time</option><option value="internship">Internship</option><option value="contract">Contract</option><option value="freelance">Freelance</option></select></label>
        </div>
        {applicationMessage && <p className={applicationMessage.includes("submitted") ? "success" : "error"} role="status">{applicationMessage}</p>}
        {isLoading && <p>Loading jobs…</p>}
        {error && <p className="error">Unable to load jobs. Please try again.</p>}
        {!isLoading && !error && visibleJobs.length === 0 && <p className="muted">No jobs match your search.</p>}
        <div className="card-grid job-card-grid">{visibleJobs.map((job) => (
          <article className="card job-card" key={job.id}>
            <span className="tag">{job.employment_type.replace("_", " ")}</span>
            <h2>{job.title}</h2>
            <p>{job.location || "Location flexible"}</p>
            <p className="muted job-description">{job.description}</p>
            {(job.salary_min || job.salary_max) && <p className="job-salary">{job.currency} {job.salary_min || ""}{job.salary_min && job.salary_max ? " - " : ""}{job.salary_max || ""}</p>}
            {localStorage.getItem("offertrust_access") ? (
              appliedJobIds.has(job.id)
                ? <button className="button secondary" type="button" disabled>Applied</button>
                : <button className="button" type="button" disabled={applyingId === job.id} onClick={() => apply(job.id)}>{applyingId === job.id ? "Submitting…" : "Apply now"}</button>
            ) : <Link className="button" to="/login">Sign in to apply</Link>}
          </article>
        ))}</div>
      </section>
    </Layout>
  );
}

function Discover() {
  const [category, setCategory] = React.useState<"all" | "candidate" | "recruiter" | "organization">("all");
  const peopleQuery = useQuery<DirectoryPerson[]>({
    queryKey: ["directory", "people"],
    queryFn: async () => (await api.get("/directory/people")).data,
  });
  const organizationsQuery = useQuery<DirectoryOrganization[]>({
    queryKey: ["directory", "organizations"],
    queryFn: async () => (await api.get("/directory/organizations")).data,
  });
  const people = React.useMemo(
    () => (peopleQuery.data || []).filter(
      (person) => category === "all" || category === person.role,
    ),
    [peopleQuery.data, category],
  );
  const organizations = category === "all" || category === "organization"
    ? organizationsQuery.data || []
    : [];
  const isLoading = peopleQuery.isLoading || organizationsQuery.isLoading;
  const hasError = peopleQuery.error || organizationsQuery.error;

  return (
    <Layout>
      <section className="page">
        <span className="eyebrow">OfferTrust directory</span>
        <h1>Discover people and organizations</h1>
        <p className="muted">Browse public candidate and recruiter profiles, plus organization records.</p>
        <div className="directory-filters" aria-label="Filter directory">
          {([
            ["all", "Everyone"],
            ["candidate", "Candidates"],
            ["recruiter", "Recruiters"],
            ["organization", "Organizations"],
          ] as const).map(([value, label]) => (
            <button
              className={`filter-button${category === value ? " selected" : ""}`}
              key={value}
              onClick={() => setCategory(value)}
              aria-pressed={category === value}
            >
              {label}
            </button>
          ))}
        </div>
        {isLoading && <p>Loading directory…</p>}
        {hasError && <p className="error">Unable to load the directory. Please try again.</p>}
        {!isLoading && !hasError && people.length === 0 && organizations.length === 0 && (
          <p className="muted">No public profiles are available yet.</p>
        )}
        <div className="card-grid">
          {people.map((person) => (
            <article className="card directory-card" key={person.user_id}>
              <div className="directory-identity">
                <Avatar name={person.full_name} src={person.avatar_url} />
                <div>
                  <span className="tag">{person.role}</span>
                  {person.is_demo && <span className="demo-label">Sample profile</span>}
                </div>
              </div>
              <h2><Link to={`/people/${person.user_id}`}>{person.full_name}</Link></h2>
              {person.headline && <p>{person.headline}</p>}
              {person.organization && <p>{person.organization}</p>}
              {person.college_name && <p>{person.college_name}</p>}
              {person.location && <p className="muted">{person.location}</p>}
              {((person.interests?.length ?? 0) > 0 || (person.languages?.length ?? 0) > 0 || (person.tool_stack?.length ?? 0) > 0) && (
                <div className="interest-list">
                  {[...new Set([...(person.interests || []), ...(person.languages || []), ...(person.tool_stack || [])])].map((interest: string) => <span className="interest" key={interest}>{interest}</span>)}
                </div>
              )}
            </article>
          ))}
          {organizations.map((organization) => (
            <article className="card directory-card" key={organization.id}>
              <div className="directory-identity">
                <Avatar name={organization.display_name} src={organization.logo_url} />
                <span className={`status ${organization.verification_status}`}>{organization.verification_status}</span>
              </div>
              {organization.is_demo && <span className="demo-label">Sample organization</span>}
              <h2><Link to={`/organizations/${organization.id}`}>{organization.display_name}</Link></h2>
              {organization.industry && <p>{organization.industry}</p>}
              {organization.description && <p className="muted">{organization.description}</p>}
              {organization.country && <p className="muted">{organization.country}</p>}
            </article>
          ))}
        </div>
      </section>
    </Layout>
  );
}

function Offers() {
  const { data, isLoading, error } = useQuery<OfferSummary[]>({
    queryKey: ["offers"],
    queryFn: async () => (await api.get("/offers")).data,
  });
  return (
    <Layout>
      <section className="page">
        <h1>Your offers</h1>
        {isLoading && <p>Loading offers…</p>}
        {error && (
          <p className="error">
            {apiError(error, "Sign in to view your offers.")}
          </p>
        )}
        {!isLoading && !error && data?.length === 0 && <p className="muted">You do not have any offers yet.</p>}
        <div className="card-grid">{data?.map((offer) => (
          <article className="card" key={offer.id}>
            <span className={`status ${offer.verification_status}`}>{offer.verification_status}</span>
            <h2>{offer.job_title}</h2>
            <p>{offer.currency} {offer.ctc}</p>
          </article>
        ))}</div>
      </section>
    </Layout>
  );
}

function AuthPage({ mode }: { mode: "login" | "register" }) {
  const navigate = useNavigate();
  const [error, setError] = React.useState("");
  const [success, setSuccess] = React.useState("");
  const [devVerificationLink, setDevVerificationLink] = React.useState("");
  const [emailForVerification, setEmailForVerification] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [existingAccount, setExistingAccount] = React.useState(false);
  async function resendVerification() {
    if (!emailForVerification) return;
    setError("");
    try {
      const { data } = await api.post("/auth/resend-verification", { email: emailForVerification });
      if (data.dev_verification_link) {
        setDevVerificationLink(data.dev_verification_link);
        setSuccess("A development verification link is ready below.");
      } else {
        setSuccess("If the account exists and is unverified, a verification email has been sent.");
      }
    } catch (err: unknown) {
      setError(apiError(err, "Unable to resend verification."));
    }
  }
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setDevVerificationLink("");
    setExistingAccount(false);
    setSubmitting(true);
    const form = new FormData(event.currentTarget);
    try {
      if (mode === "register") {
        const payload = Object.fromEntries(form);
        const { data: account } = await api.post("/auth/register", payload);
        setEmailForVerification(String(payload.email));
        if (account.email_verified) {
          const { data: session } = await api.post("/auth/login", {
            email: payload.email,
            password: payload.password,
          });
          localStorage.setItem("offertrust_access", session.access_token);
          queryClient.invalidateQueries();
          navigate("/offers");
        } else {
          setSuccess("Account created. Verify your email to finish signing in.");
          if (account.dev_verification_link) setDevVerificationLink(account.dev_verification_link);
        }
      } else {
        const { data } = await api.post("/auth/login", Object.fromEntries(form));
        localStorage.setItem("offertrust_access", data.access_token);
        queryClient.invalidateQueries();
        const me = (await api.get("/auth/me")).data;
        if (!me.email_verified) {
          setEmailForVerification(String(Object.fromEntries(form).email));
          setSuccess("Sign-in succeeded, but email verification is still required.");
          setError("");
        } else {
          navigate("/offers");
        }
      }
    } catch (err: unknown) {
      const errorCode = axios.isAxiosError(err)
        ? (err.response?.data as { error?: { code?: string } } | undefined)?.error?.code
        : undefined;
      setExistingAccount(mode === "register" && errorCode === "conflict");
      if (mode === "login" && errorCode === "email_not_verified") {
        setEmailForVerification(String(Object.fromEntries(form).email));
      }
      setError(apiError(err, mode === "login" ? "Unable to sign in. Please check your details." : "Unable to register. Please check your details."));
    } finally {
      setSubmitting(false);
    }
  }
  return (
    <Layout>
      <section className="auth">
        <form onSubmit={submit}>
          <h1>{mode === "login" ? "Welcome back" : "Create account"}</h1>
          {mode === "register" && (
            <>
              <label htmlFor="full-name">Full name</label>
              <input id="full-name" name="full_name" autoComplete="name" required />
            </>
          )}
          <label htmlFor="email">Email address</label>
          <input id="email" name="email" type="email" autoComplete="email" required />
          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            minLength={8}
            maxLength={128}
            required
          />
          {mode === "login" && <Link to="/reset-password">Forgot your password?</Link>}
          {mode === "register" && (
            <>
              <label htmlFor="role">Account type</label>
              <select id="role" name="role">
                <option value="candidate">Candidate</option>
                <option value="recruiter">Recruiter</option>
              </select>
            </>
          )}
          {error && <p className="error" role="alert">{error}</p>}
          {existingAccount && <Link to="/login">Sign in to your existing account</Link>}
{success && <p className="success" role="status">{success}</p>}
{devVerificationLink && (
  <a className="button secondary" href={devVerificationLink}>Verify email now (development)</a>
)}
{mode === "login" && emailForVerification && (
  <button className="button secondary" type="button" onClick={resendVerification}>Resend verification link</button>
)}
{success && mode === "register" && <Link className="button" to="/login">Continue to sign in</Link>}
          <button className="button" type="submit" disabled={submitting}>
            {submitting ? "Please wait…" : mode === "login" ? "Sign in" : "Register"}
          </button>
        </form>
      </section>
    </Layout>
  );
}

function Dashboard() {
  const meQuery = useQuery<CurrentUserSummary>({
    queryKey: ["me"],
    queryFn: async () => (await api.get("/auth/me")).data,
  });
  const offersQuery = useQuery<OfferSummary[]>({
    queryKey: ["offers"],
    queryFn: async () => (await api.get("/offers")).data,
  });
  const myApplicationsQuery = useQuery<ApplicationSummary[]>({
    queryKey: ["my-applications"],
    queryFn: async () => (await api.get("/applications/mine")).data,
    enabled: Boolean(meQuery.data?.roles?.includes("candidate")),
  });
  const recruiterApplicationsQuery = useQuery<ApplicationSummary[]>({
    queryKey: ["recruiter-applications"],
    queryFn: async () => (await api.get("/applications/recruiter")).data,
    enabled: Boolean(meQuery.data?.roles?.some((role: string) => role === "recruiter" || role === "admin")),
  });
  const recruiterJobsQuery = useQuery<{ items: RecruiterJobSummary[] }>({
    queryKey: ["recruiter-jobs"],
    queryFn: async () => (await api.get("/jobs/mine")).data,
    enabled: Boolean(meQuery.data?.roles?.some((role: string) => role === "recruiter" || role === "admin")),
  });
  const notificationsQuery = useQuery<NotificationSummary[]>({
    queryKey: ["notifications"],
    queryFn: async () => (await api.get("/notifications?limit=8")).data,
  });
  const consentQuery = useQuery<ConsentRequestSummary[]>({
    queryKey: ["consent"],
    queryFn: async () => (await api.get("/consent")).data,
  });
  const [actionError, setActionError] = React.useState("");

  async function consentAction(id: string, action: "approve" | "reject" | "revoke") {
    setActionError("");
    try {
      await api.post(`/consent/${id}/${action}`);
      await consentQuery.refetch();
    } catch (error: unknown) {
      setActionError(apiError(error, "Unable to update consent."));
    }
  }

  return (
    <Layout>
      <section className="page dashboard-page">
        <div className="dashboard-heading">
          <div><span className="eyebrow">Account dashboard</span><h1>Good morning, {meQuery.data?.full_name?.split(" ")[0] || "there"}</h1></div>
          {meQuery.data?.roles?.includes("recruiter") && <Link className="button" to="/organizations/manage">Create new job</Link>}
        </div>
        {meQuery.isLoading && <p>Loading your workspace…</p>}
        {meQuery.error && <p className="error">Sign in to access your dashboard.</p>}
        {meQuery.data && (
          <>
            <div className="dashboard-grid">
              {meQuery.data.roles.includes("recruiter") ? (
                <>
                  <article className="metric-card"><span>Total jobs</span><strong>{recruiterJobsQuery.data?.items?.length ?? 0}</strong></article>
                  <article className="metric-card"><span>Active jobs</span><strong>{recruiterJobsQuery.data?.items?.filter((job) => job.status === "published").length ?? 0}</strong></article>
                  <article className="metric-card"><span>Applicants</span><strong>{recruiterApplicationsQuery.data?.length ?? 0}</strong></article>
                  <article className="metric-card"><span>Offers issued</span><strong>{offersQuery.data?.length ?? 0}</strong></article>
                </>
              ) : (
                <>
                  <article className="metric-card"><span>Total applications</span><strong>{myApplicationsQuery.data?.length ?? 0}</strong></article>
                  <article className="metric-card"><span>Pending</span><strong>{myApplicationsQuery.data?.filter((item) => ["applied", "under_review"].includes(item.status)).length ?? 0}</strong></article>
                  <article className="metric-card"><span>Shortlisted</span><strong>{myApplicationsQuery.data?.filter((item) => item.status === "shortlisted").length ?? 0}</strong></article>
                  <article className="metric-card"><span>Offers</span><strong>{offersQuery.data?.length ?? 0}</strong></article>
                </>
              )}
              <article className="metric-card">
                <span>Account status</span>
                <strong>{meQuery.data.account_status}</strong>
              </article>
            </div>

            {meQuery.data.roles.includes("recruiter") && (
              <div className="dashboard-section">
                <div className="section-heading"><h2>Recent applications</h2><Link className="text-button" to="/jobs">Manage jobs</Link></div>
                {recruiterApplicationsQuery.data?.length === 0 && <p className="muted">No applications received yet.</p>}
                <div className="dashboard-table">
                  <div className="dashboard-table-row dashboard-table-head"><span>Candidate</span><span>Job</span><span>Status</span><span>Submitted</span></div>
                  {recruiterApplicationsQuery.data?.slice(0, 8).map((application) => (
                    <div className="dashboard-table-row" key={application.id}>
                      <span>{application.candidate_id.slice(0, 8)}</span>
                      <span>{application.job_id.slice(0, 8)}</span>
                      <span className={`status ${application.status}`}>{application.status.replace("_", " ")}</span>
                      <span>{new Date(application.submitted_at).toLocaleDateString()}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {!meQuery.data.roles.includes("recruiter") && (
              <div className="dashboard-section">
                <h2>Recent applications</h2>
                {myApplicationsQuery.data?.length === 0 && <p className="muted">You have not applied to a job yet.</p>}
                <div className="dashboard-table">
                  <div className="dashboard-table-row dashboard-table-head"><span>Application</span><span>Status</span><span>Submitted</span></div>
                  {myApplicationsQuery.data?.slice(0, 8).map((application) => (
                    <div className="dashboard-table-row" key={application.id}>
                      <span>{application.job_id.slice(0, 8)}</span>
                      <span className={`status ${application.status}`}>{application.status.replace("_", " ")}</span>
                      <span>{new Date(application.submitted_at).toLocaleDateString()}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="dashboard-section">
              <h2>Recent notifications</h2>
              {notificationsQuery.data?.length === 0 && <p className="muted">No new notifications.</p>}
              {notificationsQuery.data?.slice(0, 5).map((notification) => (
                <article className="notification-row" key={notification.id}>
                  <div><strong>{notification.title}</strong><p className="muted">{notification.message}</p></div>
                  {!notification.is_read && <span className="tag">New</span>}
                </article>
              ))}
            </div>

            <div className="dashboard-section">
              <h2>Consent requests</h2>
              {actionError && <p className="error">{actionError}</p>}
              {consentQuery.isLoading && <p>Loading consent requests…</p>}
              {consentQuery.data?.length === 0 && <p className="muted">No compensation requests.</p>}
              <div className="card-grid">
                {consentQuery.data?.map((request) => (
                  <article className="card" key={request.id}>
                    <span className={`status ${request.status}`}>{request.status}</span>
                    <h3>{request.requested_fields.join(", ")}</h3>
                    {request.purpose && <p className="muted">{request.purpose}</p>}
                    {request.status === "pending" && request.candidate_id === meQuery.data.id && (
                      <div className="actions">
                        <button className="button" onClick={() => consentAction(request.id, "approve")}>Approve</button>
                        <button className="button secondary" onClick={() => consentAction(request.id, "reject")}>Reject</button>
                      </div>
                    )}
                    {["pending", "approved"].includes(request.status) && (
                      <button className="button secondary" onClick={() => consentAction(request.id, "revoke")}>Revoke</button>
                    )}
                  </article>
                ))}
              </div>
            </div>
          </>
        )}
      </section>
    </Layout>
  );
}

type ProfileVisibility = "public" | "verified_only" | "private";

interface WorkExperience {
  title: string;
  company: string;
  location?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  description?: string | null;
}

interface FeaturedProject {
  name: string;
  description?: string | null;
  url?: string | null;
  technologies: string[];
}

interface ProfileFormData {
  full_name: string;
  organization?: string | null;
  headline?: string | null;
  designation?: string | null;
  bio?: string | null;
  professional_summary?: string | null;
  location?: string | null;
  college_name?: string | null;
  graduation_year?: number | null;
  current_company?: string | null;
  experience_years?: number;
  languages: string[];
  tool_stack: string[];
  work_experience: WorkExperience[];
  projects?: FeaturedProject[];
  interests?: string[];
  preferred_roles?: string[];
  github_url?: string | null;
  linkedin_url?: string | null;
  portfolio_url?: string | null;
  profile_visibility: ProfileVisibility;
  avatar_url?: string | null;
}

interface ProfileUpdateItem {
  id: string;
  author_id: string;
  author_name: string;
  role: string;
  content: string;
  update_type: string;
  metadata: {
    company?: string | null;
    company_location?: string | null;
    start_date?: string | null;
    end_date?: string | null;
    field_of_work?: string | null;
  };
  verification_status: string;
  media_url?: string | null;
  media_type?: string | null;
  avatar_url?: string | null;
  created_at: string;
}

interface FollowSummary {
  followers_count: number;
  following_count: number;
  is_following: boolean;
  is_self: boolean;
}

interface ProfileConnection {
  user_id: string;
  full_name: string;
  role: string;
  avatar_url?: string | null;
  followed_at: string;
}

function ProfilePage() {
  const authenticated = Boolean(localStorage.getItem("offertrust_access"));
  const meQuery = useQuery({
    queryKey: ["me"],
    queryFn: async () => (await api.get("/auth/me")).data,
    enabled: authenticated,
  });
  const role = meQuery.data?.roles?.includes("candidate") ? "candidate" : "recruiter";
  const profileQuery = useQuery<ProfileFormData>({
    queryKey: ["my-profile", role],
    queryFn: async () => (await api.get(`/profiles/me/${role}`)).data,
    enabled: Boolean(meQuery.data),
  });
  const resumeQuery = useQuery<{ resume_url: string | null }>({
    queryKey: ["my-resume"],
    queryFn: async () => (await api.get("/profiles/me/resume")).data,
    enabled: Boolean(meQuery.data?.roles?.includes("candidate")),
  });
  const [form, setForm] = React.useState<ProfileFormData | null>(null);
  const [message, setMessage] = React.useState("");
  const [error, setError] = React.useState("");
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    if (profileQuery.data) setForm(profileQuery.data);
  }, [profileQuery.data]);

  function updateField<K extends keyof ProfileFormData>(field: K, value: ProfileFormData[K]) {
    setForm((current) => current ? { ...current, [field]: value } : current);
  }

  function updateExperience(index: number, field: keyof WorkExperience, value: string) {
    if (!form) return;
    const workExperience = [...form.work_experience];
    workExperience[index] = { ...workExperience[index], [field]: value };
    updateField("work_experience", workExperience);
  }

  function updateProject(index: number, field: keyof FeaturedProject, value: string | string[]) {
    if (!form) return;
    const projects = [...(form.projects || [])];
    projects[index] = { ...projects[index], [field]: value };
    updateField("projects", projects);
  }

  async function saveProfile(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!form) return;
    setSaving(true);
    setError("");
    setMessage("");
    const workExperience = form.work_experience.map((item) => ({
      ...item,
      start_date: item.start_date || null,
      end_date: item.end_date || null,
    }));
    const payload = role === "candidate"
      ? {
          full_name: form.full_name,
          headline: form.headline,
          bio: form.bio,
          location: form.location,
          current_company: form.current_company,
          experience_years: Number(form.experience_years || 0),
          college_name: form.college_name,
          graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
          languages: form.languages,
          tool_stack: form.tool_stack,
          work_experience: workExperience,
          projects: form.projects || [],
          interests: form.interests || [],
          preferred_roles: form.preferred_roles || [],
          github_url: form.github_url,
          linkedin_url: form.linkedin_url,
          portfolio_url: form.portfolio_url,
          profile_visibility: form.profile_visibility,
        }
      : {
          full_name: form.full_name,
          designation: form.designation,
          professional_summary: form.professional_summary,
          location: form.location,
          languages: form.languages,
          tool_stack: form.tool_stack,
          work_experience: workExperience,
          profile_visibility: form.profile_visibility,
        };
    try {
      await api.patch(`/profiles/me/${role}`, payload);
      await profileQuery.refetch();
      queryClient.invalidateQueries({ queryKey: ["directory"] });
      setMessage("Your profile has been saved.");
    } catch (saveError: unknown) {
      setError(apiError(saveError, "Unable to save your profile."));
    } finally {
      setSaving(false);
    }
  }

  async function changePhoto(file?: File) {
    if (!file) return;
    setError("");
    setMessage("");
    const body = new FormData();
    body.append("file", file);
    try {
      await api.post("/profiles/me/photo", body);
      await profileQuery.refetch();
      queryClient.invalidateQueries({ queryKey: ["directory"] });
      setMessage("Profile photo updated.");
    } catch (photoError: unknown) {
      setError(apiError(photoError, "Unable to upload this image. Use a JPEG, PNG, or WebP under 5 MB."));
    }
  }

  async function removePhoto() {
    setError("");
    try {
      await api.delete("/profiles/me/photo");
      await profileQuery.refetch();
      queryClient.invalidateQueries({ queryKey: ["directory"] });
      setMessage("Profile photo removed.");
    } catch (photoError: unknown) {
      setError(apiError(photoError, "Unable to remove the profile photo."));
    }
  }

  async function changeResume(file?: File) {
    if (!file) return;
    setError("");
    setMessage("");
    const body = new FormData();
    body.append("file", file);
    try {
      await api.post("/profiles/me/resume", body);
      await resumeQuery.refetch();
      setMessage("Resume uploaded. Only you can access its signed download link.");
    } catch (resumeError: unknown) {
      setError(apiError(resumeError, "Upload a PDF or DOCX file within the configured size limit."));
    }
  }

  async function removeResume() {
    setError("");
    setMessage("");
    try {
      await api.delete("/profiles/me/resume");
      await resumeQuery.refetch();
      setMessage("Resume removed.");
    } catch (resumeError: unknown) {
      setError(apiError(resumeError, "Unable to remove your resume."));
    }
  }

  if (!authenticated || meQuery.error) {
    if (!authenticated) {
      return <Layout><section className="page"><p className="error" role="alert">Sign in to manage your profile. <Link to="/login">Sign in</Link></p></section></Layout>;
    }
    const sessionExpired = axios.isAxiosError(meQuery.error) && meQuery.error.response?.status === 401;
    return (
      <Layout>
        <section className="page">
          {sessionExpired
            ? <p className="error" role="alert">Your session has expired. <Link to="/login">Sign in again</Link>.</p>
            : <p className="error" role="alert">{apiError(meQuery.error, "Unable to reach your account. Check that the backend API is running.")}</p>}
        </section>
      </Layout>
    );
  }
  if (meQuery.isLoading || profileQuery.isLoading) {
    return <Layout><section className="page"><p>Loading your profile…</p></section></Layout>;
  }

  return (
    <Layout>
      <section className="page">
        <div className="page-heading">
          <div><span className="eyebrow">Your professional identity</span><h1>Profile</h1></div>
          <Link className="button secondary" to="/settings">Account settings</Link>
        </div>
        {profileQuery.error && <p className="error" role="alert">{apiError(profileQuery.error, "Unable to load your profile. Check that the backend is running and the database migration is applied.")}</p>}
        {form && (
          <div className="profile-layout">
            <div className="profile-main">
              <section className="card profile-editor">
                <div className="profile-cover" />
                <div className="profile-intro">
                  <Avatar name={form.full_name} src={form.avatar_url} size="large" />
                  <div>
                    <h2>{form.full_name}</h2>
                    <p className="muted">{role === "candidate" ? form.headline || "Add a headline to introduce yourself." : form.designation || "Recruiting professional"}</p>
                  </div>
                  <div className="photo-actions">
                    <label className="button secondary file-button">
                      Update photo
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        aria-label="Upload profile photo"
                        onChange={(event) => changePhoto(event.currentTarget.files?.[0])}
                      />
                    </label>
                    {form.avatar_url && <button className="text-button" type="button" onClick={removePhoto}>Remove</button>}
                  </div>
                </div>

                <form className="profile-form" onSubmit={saveProfile}>
                  <div className="form-grid">
                    <label>Full name<input value={form.full_name || ""} maxLength={150} onChange={(event) => updateField("full_name", event.target.value)} required /></label>
                    {role === "candidate"
                      ? <label>Professional headline<input value={form.headline || ""} maxLength={200} onChange={(event) => updateField("headline", event.target.value)} /></label>
                      : <label>Designation<input value={form.designation || ""} maxLength={150} onChange={(event) => updateField("designation", event.target.value)} /></label>}
                    <label>Location<input value={form.location || ""} maxLength={150} placeholder="City, country or remote" onChange={(event) => updateField("location", event.target.value)} /></label>
                    {role === "candidate" && <>
                      <label>Current company<input value={form.current_company || ""} maxLength={200} onChange={(event) => updateField("current_company", event.target.value)} /></label>
                      <label>Years of experience<input type="number" min="0" max="70" value={form.experience_years || 0} onChange={(event) => updateField("experience_years", Number(event.target.value))} /></label>
                      <label>Education<input value={form.college_name || ""} maxLength={200} onChange={(event) => updateField("college_name", event.target.value)} /></label>
                      <label>Graduation year<input type="number" min="1950" max="2100" value={form.graduation_year || ""} onChange={(event) => updateField("graduation_year", event.target.value ? Number(event.target.value) : null)} /></label>
                    </>}
                    <label className="full-width">About you
                      <textarea
                        rows={5}
                        maxLength={4000}
                        value={role === "candidate" ? form.bio || "" : form.professional_summary || ""}
                        onChange={(event) => updateField(role === "candidate" ? "bio" : "professional_summary", event.target.value)}
                        placeholder="Share your professional focus, strengths, and what you are looking for."
                      />
                    </label>
                    <label>Languages
                      <input value={form.languages.join(", ")} onChange={(event) => updateField("languages", event.target.value.split(",").map((item) => item.trim()).filter(Boolean))} placeholder="English, Hindi" />
                    </label>
                    <label>Tools and skills
                      <input value={form.tool_stack.join(", ")} onChange={(event) => updateField("tool_stack", event.target.value.split(",").map((item) => item.trim()).filter(Boolean))} placeholder="Python, SQL, Figma" />
                    </label>
                    {role === "candidate" && <>
                      <label>Areas of interest
                        <input value={(form.interests || []).join(", ")} onChange={(event) => updateField("interests", event.target.value.split(",").map((item) => item.trim()).filter(Boolean))} placeholder="Fintech, data platforms" />
                      </label>
                      <label>Roles you are interested in
                        <input value={(form.preferred_roles || []).join(", ")} onChange={(event) => updateField("preferred_roles", event.target.value.split(",").map((item) => item.trim()).filter(Boolean))} placeholder="Backend engineer, analyst" />
                      </label>
                      <label>GitHub URL<input type="url" maxLength={255} value={form.github_url || ""} onChange={(event) => updateField("github_url", event.target.value)} /></label>
                      <label>LinkedIn URL<input type="url" maxLength={255} value={form.linkedin_url || ""} onChange={(event) => updateField("linkedin_url", event.target.value)} /></label>
                      <label className="full-width">Portfolio URL<input type="url" maxLength={255} value={form.portfolio_url || ""} onChange={(event) => updateField("portfolio_url", event.target.value)} /></label>
                    </>}
                    <div className="full-width experience-editor">
                      <div className="section-heading">
                        <div><h3>Experience</h3><p className="muted">Add roles that help others understand your career journey.</p></div>
                        <button className="button secondary" type="button" onClick={() => updateField("work_experience", [...form.work_experience, { title: "", company: "" }])}>Add experience</button>
                      </div>
                      {form.work_experience.map((experience, index) => (
                        <div className="experience-row" key={`${index}-${experience.company}`}>
                          <label>Role<input value={experience.title} maxLength={150} onChange={(event) => updateExperience(index, "title", event.target.value)} required /></label>
                          <label>Company<input value={experience.company} maxLength={150} onChange={(event) => updateExperience(index, "company", event.target.value)} required /></label>
                          <label>Start date<input type="date" value={experience.start_date || ""} onChange={(event) => updateExperience(index, "start_date", event.target.value)} /></label>
                          <label>End date<input type="date" value={experience.end_date || ""} onChange={(event) => updateExperience(index, "end_date", event.target.value)} /></label>
                          <label className="full-width">Description<textarea rows={2} maxLength={1500} value={experience.description || ""} onChange={(event) => updateExperience(index, "description", event.target.value)} /></label>
                          <button className="text-button" type="button" onClick={() => updateField("work_experience", form.work_experience.filter((_, itemIndex) => itemIndex !== index))}>Remove experience</button>
                        </div>
                      ))}
                    </div>
                    {role === "candidate" && <div className="full-width experience-editor">
                      <div className="section-heading">
                        <div><h3>Featured projects</h3><p className="muted">Showcase selected work, links, and the tools you used.</p></div>
                        <button className="button secondary" type="button" onClick={() => updateField("projects", [...(form.projects || []), { name: "", technologies: [] }])}>Add project</button>
                      </div>
                      {(form.projects || []).map((project, index) => (
                        <div className="experience-row" key={`${index}-${project.name}`}>
                          <label>Project name<input value={project.name} maxLength={120} onChange={(event) => updateProject(index, "name", event.target.value)} required /></label>
                          <label>Project URL<input type="url" value={project.url || ""} maxLength={255} onChange={(event) => updateProject(index, "url", event.target.value)} /></label>
                          <label className="full-width">Description<textarea rows={2} maxLength={1500} value={project.description || ""} onChange={(event) => updateProject(index, "description", event.target.value)} /></label>
                          <label className="full-width">Technologies<input value={project.technologies.join(", ")} onChange={(event) => updateProject(index, "technologies", event.target.value.split(",").map((item) => item.trim()).filter(Boolean))} placeholder="React, FastAPI, PostgreSQL" /></label>
                          <button className="text-button" type="button" onClick={() => updateField("projects", (form.projects || []).filter((_, itemIndex) => itemIndex !== index))}>Remove project</button>
                        </div>
                      ))}
                    </div>}
                    <label className="full-width">Profile visibility
                      <select value={form.profile_visibility} onChange={(event) => updateField("profile_visibility", event.target.value as ProfileVisibility)}>
                        <option value="public">Public — visible in Discover</option>
                        <option value="verified_only">Verified recruiters only</option>
                        <option value="private">Private — only you and administrators</option>
                      </select>
                    </label>
                  </div>
                  {error && <p className="error" role="alert">{error}</p>}
                  {message && <p className="success" role="status">{message}</p>}
                  <button className="button" type="submit" disabled={saving}>{saving ? "Saving…" : "Save profile"}</button>
                </form>
              </section>
              {role === "candidate" && (
                <section className="card profile-document-card">
                  <div>
                    <span className="eyebrow">Private document</span>
                    <h2>Resume or profile data</h2>
                    <p className="muted">Upload a PDF or DOCX resume. Its signed download link is private to your account.</p>
                  </div>
                  <div className="document-actions">
                    <label className="button secondary file-button">
                      Upload resume
                      <input
                        type="file"
                        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                        aria-label="Upload resume PDF or DOCX"
                        onChange={(event) => changeResume(event.currentTarget.files?.[0])}
                      />
                    </label>
                    {resumeQuery.data?.resume_url && (
                      <>
                        <a href={mediaUrl(resumeQuery.data.resume_url)} target="_blank" rel="noreferrer">View resume</a>
                        <button className="text-button" type="button" onClick={removeResume}>Remove resume</button>
                      </>
                    )}
                  </div>
                  {resumeQuery.error && <p className="error" role="alert">{apiError(resumeQuery.error, "Unable to load your resume status.")}</p>}
                </section>
              )}
              {meQuery.data?.id && <FollowControls userId={meQuery.data.id} />}
              {meQuery.data?.id && <ProfileUpdates userId={meQuery.data.id} own />}
            </div>
            <aside className="profile-aside">
              <section className="card">
                <span className="eyebrow">Your visibility</span>
                <h3>{form.profile_visibility.replace("_", " ")}</h3>
                <p className="muted">Your profile setting controls who can discover your profile and professional updates.</p>
                <Link to="/settings">Manage account settings</Link>
              </section>
              <section className="card">
                <h3>Build your career network</h3>
                <p className="muted">Find verified roles and connect your profile details to the OfferTrust community.</p>
                <Link className="button secondary" to="/discover">Explore profiles</Link>
              </section>
            </aside>
          </div>
        )}
      </section>
    </Layout>
  );
}

function FollowControls({ userId }: { userId: string }) {
  const authenticated = Boolean(localStorage.getItem("offertrust_access"));
  const [connectionList, setConnectionList] = React.useState<"followers" | "following" | null>(null);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState("");
  const followQuery = useQuery<FollowSummary>({
    queryKey: ["profile-follow", userId],
    queryFn: async () => (await api.get(`/profiles/${userId}/follow`)).data,
    enabled: Boolean(userId),
  });
  const connectionsQuery = useQuery<ProfileConnection[]>({
    queryKey: ["profile-connections", userId, connectionList],
    queryFn: async () => (
      await api.get(`/profiles/${userId}/${connectionList || "followers"}`)
    ).data,
    enabled: Boolean(connectionList),
  });
  const summary = followQuery.data;

  async function toggleFollow() {
    if (!summary || summary.is_self) return;
    setError("");
    setSaving(true);
    try {
      const { data } = summary.is_following
        ? await api.delete(`/profiles/${userId}/follow`)
        : await api.post(`/profiles/${userId}/follow`);
      queryClient.setQueryData(["profile-follow", userId], data);
      await queryClient.invalidateQueries({ queryKey: ["profile-connections", userId] });
    } catch (followError: unknown) {
      setError(apiError(followError, "Unable to update your following list."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="card follow-panel" aria-label="Profile network">
      {followQuery.error && <p className="error" role="alert">{apiError(followQuery.error, "Unable to load follow details.")}</p>}
      <div className="follow-panel-main">
        <div className="follow-stats">
          <button
            className="text-button"
            type="button"
            aria-expanded={connectionList === "followers"}
            onClick={() => setConnectionList(connectionList === "followers" ? null : "followers")}
          >
            <strong>{summary?.followers_count ?? 0}</strong> Followers
          </button>
          <button
            className="text-button"
            type="button"
            aria-expanded={connectionList === "following"}
            onClick={() => setConnectionList(connectionList === "following" ? null : "following")}
          >
            <strong>{summary?.following_count ?? 0}</strong> Following
          </button>
        </div>
        {summary?.is_self
          ? <span className="muted">Your profile</span>
          : authenticated
            ? <button className="button secondary" type="button" onClick={toggleFollow} disabled={saving || !summary}>
                {saving ? "Updating…" : summary?.is_following ? "Following · Unfollow" : "Follow"}
              </button>
            : <Link className="button secondary" to="/login">Sign in to follow</Link>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {connectionList && (
        <div className="connection-list">
          {connectionsQuery.isLoading && <p>Loading {connectionList}…</p>}
          {connectionsQuery.error && <p className="error" role="alert">{apiError(connectionsQuery.error, `Unable to load ${connectionList}.`)}</p>}
          {connectionsQuery.data?.length === 0 && <p className="muted">No {connectionList} yet.</p>}
          {connectionsQuery.data?.map((connection) => (
            <Link className="connection-item" to={`/people/${connection.user_id}`} key={connection.user_id}>
              <Avatar name={connection.full_name} src={connection.avatar_url} size="small" />
              <span><strong>{connection.full_name}</strong><small>{connection.role}</small></span>
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

function UpdateComposer({ afterPost }: { afterPost: () => void }) {
  const [content, setContent] = React.useState("");
  const [updateType, setUpdateType] = React.useState("general");
  const [metadata, setMetadata] = React.useState({
    company: "",
    company_location: "",
    start_date: "",
    end_date: "",
    field_of_work: "",
  });
  const [media, setMedia] = React.useState<File | null>(null);
  const [error, setError] = React.useState("");
  const [posting, setPosting] = React.useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setPosting(true);
    try {
      const { data: update } = await api.post("/profiles/me/updates", {
        content,
        update_type: updateType,
        ...(updateType === "internship"
          ? { metadata: { ...metadata, end_date: metadata.end_date || null } }
          : {}),
      });
      if (media) {
        const body = new FormData();
        body.append("file", media);
        try {
          await api.post(`/profiles/me/updates/${update.id}/media`, body);
        } catch (mediaError: unknown) {
          setContent("");
          setMedia(null);
          afterPost();
          setError(`Update shared, but its attachment failed to upload: ${apiError(mediaError, "try a smaller JPEG, PNG, WebP, MP4, or WebM file.")}`);
          return;
        }
      }
      setContent("");
      setMedia(null);
      afterPost();
    } catch (postError: unknown) {
      setError(apiError(postError, "Unable to post this update."));
    } finally {
      setPosting(false);
    }
  }

  return (
    <form className="card update-composer" onSubmit={submit}>
      <label htmlFor="professional-update">Share a professional update</label>
      <textarea id="professional-update" rows={3} maxLength={3000} value={content} onChange={(event) => setContent(event.target.value)} placeholder="Share a project milestone, career update, or something you learned." required />
      <div className="quick-update-options" aria-label="Quick update templates">
        <span className="muted">Quick updates:</span>
        {[
          ["New role", "Quick update: I started a new role."],
          ["Project", "Quick update: I completed a project milestone."],
          ["Learning", "Quick update: I learned something new."],
        ].map(([label, text]) => (
          <button
            className="filter-button"
            key={label}
            type="button"
            onClick={() => {
              setUpdateType("quick");
              setContent(text);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <div className="composer-controls">
        <label>Update type
          <select value={updateType} onChange={(event) => setUpdateType(event.target.value)}>
            <option value="general">General</option>
            <option value="career">Career</option>
            <option value="project">Project</option>
            <option value="learning">Learning</option>
            <option value="internship">Internship</option>
            <option value="quick">Quick update</option>
          </select>
        </label>
        <label className="button secondary file-button">
          Add photo or video
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp,video/mp4,video/webm"
            aria-label="Attach a photo or video"
            onChange={(event) => setMedia(event.currentTarget.files?.[0] || null)}
          />
        </label>
        <button className="button" type="submit" disabled={posting || !content.trim()}>{posting ? "Posting…" : "Share update"}</button>
      </div>
      {media && <p className="muted">Attachment: {media.name} <button className="text-button" type="button" onClick={() => setMedia(null)}>Remove</button></p>}
      {updateType === "internship" && (
        <fieldset className="update-metadata">
          <legend>Internship details for review</legend>
          <div className="form-grid">
            <label>Company<input required maxLength={200} value={metadata.company} onChange={(event) => setMetadata({ ...metadata, company: event.target.value })} /></label>
            <label>Company location<input required maxLength={200} placeholder="City or remote" value={metadata.company_location} onChange={(event) => setMetadata({ ...metadata, company_location: event.target.value })} /></label>
            <label>Start date<input required type="date" value={metadata.start_date} onChange={(event) => setMetadata({ ...metadata, start_date: event.target.value })} /></label>
            <label>End date<input type="date" value={metadata.end_date} onChange={(event) => setMetadata({ ...metadata, end_date: event.target.value })} /></label>
            <label className="full-width">Field of work<input required maxLength={200} placeholder="Backend engineering" value={metadata.field_of_work} onChange={(event) => setMetadata({ ...metadata, field_of_work: event.target.value })} /></label>
          </div>
          <p className="muted">These details can be submitted for review. They are not verified until an administrator completes the review.</p>
        </fieldset>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </form>
  );
}

function UpdateCards({
  updates,
  ownId,
  onDelete,
  canVerify = false,
}: {
  updates: ProfileUpdateItem[];
  ownId?: string;
  onDelete?: () => void;
  canVerify?: boolean;
}) {
  const [deleteError, setDeleteError] = React.useState("");
  if (!updates.length) return <p className="muted">No professional updates yet.</p>;
  return (
    <div className="update-list">
      {deleteError && <p className="error" role="alert">{deleteError}</p>}
      {updates.map((update) => (
        <article className="card update-card" key={update.id}>
          <div className="update-author">
            <Avatar name={update.author_name} src={update.avatar_url} size="small" />
            <div><strong>{update.author_name}</strong><span className="muted">{update.role} · {new Date(update.created_at).toLocaleDateString()}</span></div>
            <span className="tag">{update.update_type}</span>
          </div>
          <p className="update-content">{update.content}</p>
          {update.update_type === "internship" && (
            <div className="internship-details">
              <div><strong>{update.metadata.company}</strong><span>{update.metadata.company_location}</span></div>
              <div><strong>Field</strong><span>{update.metadata.field_of_work}</span></div>
              <div><strong>Period</strong><span>{update.metadata.start_date || "Start date pending"} – {update.metadata.end_date || "Present"}</span></div>
              <span className={`status ${update.verification_status}`}>Internship {update.verification_status.replace(/_/g, " ")}</span>
            </div>
          )}
          {update.media_url && update.media_type?.startsWith("image/") && (
            <img className="update-media" src={mediaUrl(update.media_url)} alt="Photo attached to this professional update" />
          )}
          {update.media_url && update.media_type?.startsWith("video/") && (
            <video className="update-media" controls preload="metadata">
              <source src={mediaUrl(update.media_url)} type={update.media_type} />
              Your browser does not support embedded video.
            </video>
          )}
          {ownId === update.author_id && canVerify && update.update_type === "internship" && !["pending", "in_review", "verified"].includes(update.verification_status) && (
            <button className="text-button" type="button" onClick={async () => {
              setDeleteError("");
              try {
                await api.post(`/profiles/me/updates/${update.id}/verification`);
                onDelete?.();
              } catch (verificationError: unknown) {
                setDeleteError(apiError(verificationError, "Unable to submit this update for verification."));
              }
            }}>Request internship verification</button>
          )}
          {ownId === update.author_id && <button className="text-button" type="button" onClick={async () => {
            setDeleteError("");
            try {
              await api.delete(`/profiles/me/updates/${update.id}`);
              onDelete?.();
            } catch (deleteFailure: unknown) {
              setDeleteError(apiError(deleteFailure, "Unable to delete this update."));
            }
          }}>Delete update</button>}
        </article>
      ))}
    </div>
  );
}

function ProfileUpdates({ userId, own = false }: { userId: string; own?: boolean }) {
  const updatesQuery = useQuery<ProfileUpdateItem[]>({
    queryKey: ["profile-updates", userId],
    queryFn: async () => (await api.get(`/profiles/${userId}/updates`)).data,
  });
  const meQuery = useQuery({ queryKey: ["me"], queryFn: async () => (await api.get("/auth/me")).data, enabled: own });
  const canVerify = Boolean(meQuery.data?.roles?.includes("candidate"));

  async function refresh() {
    await updatesQuery.refetch();
    queryClient.invalidateQueries({ queryKey: ["updates-feed"] });
  }

  return (
    <section className="activity-section">
      <div className="section-heading"><div><span className="eyebrow">Activity</span><h2>Professional updates</h2></div></div>
      {own && <UpdateComposer afterPost={refresh} />}
      {updatesQuery.isLoading && <p>Loading updates…</p>}
      {updatesQuery.error && <p className="error" role="alert">{apiError(updatesQuery.error, "Unable to load updates.")}</p>}
      {updatesQuery.data && <UpdateCards updates={updatesQuery.data} ownId={own ? meQuery.data?.id : undefined} onDelete={refresh} canVerify={canVerify} />}
    </section>
  );
}

function UpdatesPage() {
  const [scope, setScope] = React.useState<"following" | "public">("following");
  const meQuery = useQuery({ queryKey: ["me"], queryFn: async () => (await api.get("/auth/me")).data });
  const feedScope = meQuery.data ? scope : "public";
  const preferencesQuery = useQuery({
    queryKey: ["account-settings"],
    queryFn: async () => (await api.get("/settings")).data,
    enabled: Boolean(meQuery.data),
  });
  const updatesQuery = useQuery<ProfileUpdateItem[]>({
    queryKey: ["updates-feed", feedScope],
    queryFn: async () => (await api.get("/profiles/updates/feed", { params: { scope: feedScope } })).data,
  });
  const communityUpdatesEnabled = !meQuery.data || preferencesQuery.data?.network_updates !== false;

  return (
    <Layout>
      <section className="page updates-page">
        <div className="page-heading"><div><span className="eyebrow">Community</span><h1>Professional updates</h1><p className="muted">Career notes, project milestones, and practical learnings from the OfferTrust community.</p></div></div>
        <div className="updates-layout">
          <div className="update-list-column">
            {meQuery.data && <UpdateComposer afterPost={() => updatesQuery.refetch()} />}
            {meQuery.data && (
              <div className="directory-filters" aria-label="Update feed">
                <button className={`filter-button${feedScope === "following" ? " selected" : ""}`} type="button" onClick={() => setScope("following")}>Following</button>
                <button className={`filter-button${feedScope === "public" ? " selected" : ""}`} type="button" onClick={() => setScope("public")}>Public updates</button>
              </div>
            )}
            {updatesQuery.isLoading && <p>Loading updates…</p>}
            {updatesQuery.error && <p className="error" role="alert">{apiError(updatesQuery.error, "Unable to load the community feed.")}</p>}
            {!communityUpdatesEnabled && <p className="muted">Community updates are turned off in your settings. <Link to="/settings">Change preference</Link>.</p>}
            {communityUpdatesEnabled && updatesQuery.data?.length === 0 && (
              <p className="muted">
                {feedScope === "following"
                  ? <>No updates from people you follow yet. <Link to="/discover">Discover public profiles</Link> and follow people to see their updates here.</>
                  : "No public updates are available yet."}
              </p>
            )}
            {updatesQuery.data && updatesQuery.data.length > 0 && (
              <UpdateCards
                updates={updatesQuery.data}
                ownId={meQuery.data?.id}
                onDelete={() => updatesQuery.refetch()}
                canVerify={Boolean(meQuery.data?.roles?.includes("candidate"))}
              />
            )}
          </div>
          <aside className="card updates-guidance">
            <h2>Keep it useful</h2>
            <p className="muted">Share professional progress and helpful learning. Profile privacy settings also apply to your updates.</p>
            {meQuery.data
              ? <Link to="/profile">Edit your profile</Link>
              : <Link to="/login">Sign in to share an update</Link>}
          </aside>
        </div>
      </section>
    </Layout>
  );
}

function PublicProfilePage() {
  const { userId = "" } = useParams();
  const profileQuery = useQuery<ProfileFormData & { role: string }>({
    queryKey: ["public-profile", userId],
    queryFn: async () => (await api.get(`/profiles/${userId}`)).data,
    enabled: Boolean(userId),
  });

  return (
    <Layout>
      <section className="page">
        {profileQuery.isLoading && <p>Loading profile…</p>}
        {profileQuery.error && <p className="error" role="alert">{apiError(profileQuery.error, "This profile is unavailable or private.")}</p>}
        {profileQuery.data && <>
          <section className="card public-profile-hero">
            <div className="profile-cover" />
            <div className="profile-intro">
              <Avatar name={profileQuery.data.full_name} src={profileQuery.data.avatar_url} size="large" />
              <div><span className="tag">{profileQuery.data.role}</span><h1>{profileQuery.data.full_name}</h1><p className="muted">{profileQuery.data.headline || "OfferTrust member"}{profileQuery.data.organization ? ` · ${profileQuery.data.organization}` : ""}{profileQuery.data.location ? ` · ${profileQuery.data.location}` : ""}</p></div>
            </div>
            {profileQuery.data.bio && <p className="profile-about">{profileQuery.data.bio}</p>}
          </section>
          <FollowControls userId={userId} />
          <div className="public-profile-grid">
            <div className="card">
              <h2>Career and education</h2>
              {profileQuery.data.current_company && <p><strong>Current company:</strong> {profileQuery.data.current_company}</p>}
              {profileQuery.data.college_name && <p><strong>Education:</strong> {profileQuery.data.college_name}{profileQuery.data.graduation_year ? ` · ${profileQuery.data.graduation_year}` : ""}</p>}
              {(profileQuery.data.experience_years || 0) > 0 && <p><strong>Experience:</strong> {profileQuery.data.experience_years} years</p>}
              <div className="interest-list">
                {[...(profileQuery.data.languages || []), ...(profileQuery.data.tool_stack || []), ...(profileQuery.data.interests || [])].map((tag) => <span className="interest" key={tag}>{tag}</span>)}
              </div>
              <div className="profile-links">
                {([
                  ["GitHub", profileQuery.data.github_url],
                  ["LinkedIn", profileQuery.data.linkedin_url],
                  ["Portfolio", profileQuery.data.portfolio_url],
                ] as const).map(([label, url]) => {
                  const safeUrl = safeExternalUrl(url);
                  return safeUrl ? <a href={safeUrl} key={label} target="_blank" rel="noreferrer">{label}</a> : null;
                })}
              </div>
              {profileQuery.data.work_experience?.map((item, index) => (
                <div className="experience-item" key={`${item.company}-${index}`}><h3>{item.title}</h3><p>{item.company}{item.location ? ` · ${item.location}` : ""}</p><p className="muted">{item.start_date || "Start"} – {item.end_date || "Present"}</p>{item.description && <p>{item.description}</p>}</div>
              ))}
              {(profileQuery.data.projects || []).length > 0 && <section className="featured-projects">
                <h2>Featured projects</h2>
                {(profileQuery.data.projects || []).map((project, index) => {
                  const safeUrl = safeExternalUrl(project.url);
                  return <article className="experience-item" key={`${index}-${project.name}`}>
                    <h3>{safeUrl ? <a href={safeUrl} target="_blank" rel="noreferrer">{project.name}</a> : project.name}</h3>
                    {project.description && <p>{project.description}</p>}
                    <div className="interest-list">{project.technologies.map((technology) => <span className="interest" key={technology}>{technology}</span>)}</div>
                  </article>;
                })}
              </section>}
            </div>
            <aside className="card"><h2>OfferTrust privacy</h2><p className="muted">Compensation remains private unless you approve a specific, time-limited consent request.</p><span className="status verified">Consent-led sharing</span></aside>
          </div>
          <ProfileUpdates userId={userId} />
        </>}
      </section>
    </Layout>
  );
}

function AccountSettingsPage() {
  const meQuery = useQuery({ queryKey: ["me"], queryFn: async () => (await api.get("/auth/me")).data });
  const settingsQuery = useQuery({
    queryKey: ["account-settings"],
    queryFn: async () => (await api.get("/settings")).data,
  });
  const [preferences, setPreferences] = React.useState({ theme: "system", email_updates: true, network_updates: true });
  const [message, setMessage] = React.useState("");
  const [error, setError] = React.useState("");
  const [passwordError, setPasswordError] = React.useState("");
  const [passwordMessage, setPasswordMessage] = React.useState("");
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    if (settingsQuery.data) setPreferences(settingsQuery.data);
  }, [settingsQuery.data]);
  React.useEffect(() => {
    if (preferences.theme === "system") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", preferences.theme);
  }, [preferences.theme]);

  async function saveSettings(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const { data } = await api.put("/settings", preferences);
      setPreferences(data);
      setMessage("Your settings have been saved.");
    } catch (saveError: unknown) {
      setError(apiError(saveError, "Unable to save settings."));
    } finally {
      setSaving(false);
    }
  }

  async function changePassword(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPasswordError("");
    setPasswordMessage("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const currentPassword = String(form.get("current_password") || "");
    const newPassword = String(form.get("new_password") || "");
    if (newPassword !== String(form.get("confirm_password") || "")) {
      setPasswordError("The new passwords do not match.");
      return;
    }
    try {
      await api.post("/auth/change-password", { current_password: currentPassword, new_password: newPassword });
      formElement.reset();
      setPasswordMessage("Password changed successfully.");
    } catch (changeError: unknown) {
      setPasswordError(apiError(changeError, "Unable to change your password."));
    }
  }

  return (
    <Layout>
      <section className="page settings-page">
        <span className="eyebrow">Make OfferTrust yours</span><h1>Settings</h1>
        {settingsQuery.error && <p className="error" role="alert">{apiError(settingsQuery.error, "Unable to load settings. Check that the backend API is running.")}</p>}
        <div className="settings-layout">
          <nav className="settings-tabs" aria-label="Settings sections">
            <a href="#preferences">Preferences</a><a href="#account-security">Account security</a><Link to="/profile">Profile details</Link>
            {meQuery.data?.roles?.some((role: string) => role === "recruiter" || role === "admin") && <Link to="/organizations/manage">Organization profile</Link>}
          </nav>
          <div className="settings-content">
            <section id="preferences" className="card settings-card">
              <h2>Display and updates</h2>
              <p className="muted">Choose how OfferTrust looks and which product updates you receive.</p>
              <form className="settings-form" onSubmit={saveSettings}>
                <label>Appearance
                  <select value={preferences.theme} onChange={(event) => setPreferences({ ...preferences, theme: event.target.value })}>
                    <option value="system">Use device setting</option><option value="light">Light</option><option value="dark">Dark</option>
                  </select>
                </label>
                <label className="toggle-row"><span><strong>Email updates</strong><small>Preference for non-security product email; security messages remain enabled.</small></span><input type="checkbox" checked={preferences.email_updates} onChange={(event) => setPreferences({ ...preferences, email_updates: event.target.checked })} /></label>
                <label className="toggle-row"><span><strong>Community updates</strong><small>Show professional activity in your Updates feed.</small></span><input type="checkbox" checked={preferences.network_updates} onChange={(event) => setPreferences({ ...preferences, network_updates: event.target.checked })} /></label>
                {error && <p className="error" role="alert">{error}</p>}{message && <p className="success" role="status">{message}</p>}
                <button className="button" type="submit" disabled={saving}>{saving ? "Saving…" : "Save preferences"}</button>
              </form>
            </section>
            <section id="account-security" className="card settings-card">
              <h2>Change password</h2>
              <p className="muted">Use your current password to set a new password. Forgot it? <Link to="/reset-password">Reset it by email</Link>.</p>
              <form className="settings-form" onSubmit={changePassword}>
                <label>Current password<input name="current_password" type="password" autoComplete="current-password" required /></label>
                <label>New password<input name="new_password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required /></label>
                <label>Confirm new password<input name="confirm_password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required /></label>
                {passwordError && <p className="error" role="alert">{passwordError}</p>}{passwordMessage && <p className="success" role="status">{passwordMessage}</p>}
                <button className="button" type="submit">Update password</button>
              </form>
            </section>
          </div>
        </div>
      </section>
    </Layout>
  );
}

function PasswordResetPage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const [message, setMessage] = React.useState("");
  const [error, setError] = React.useState("");

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setError("");
    const form = new FormData(event.currentTarget);
    try {
      if (token) {
        const password = String(form.get("new_password") || "");
        if (password !== String(form.get("confirm_password") || "")) {
          setError("The new passwords do not match.");
          return;
        }
        await api.post("/auth/password-reset/complete", { token, new_password: password });
        setMessage("Password reset. You can now sign in.");
      } else {
        await api.post("/auth/password-reset/initiate", { email: String(form.get("email") || "") });
        setMessage("If an account exists for that email, reset instructions have been sent.");
      }
    } catch (resetError: unknown) {
      setError(apiError(resetError, "Unable to reset the password."));
    }
  }

  return (
    <Layout>
      <section className="auth"><form onSubmit={submit}>
        <span className="eyebrow">Account security</span>
        <h1>{token ? "Choose a new password" : "Reset your password"}</h1>
        {token
          ? <><label>New password<input name="new_password" type="password" minLength={8} maxLength={128} required /></label><label>Confirm password<input name="confirm_password" type="password" minLength={8} maxLength={128} required /></label></>
          : <><p className="muted">We will send a reset link if the account matches.</p><label>Email address<input name="email" type="email" autoComplete="email" required /></label></>}
        {error && <p className="error" role="alert">{error}</p>}{message && <p className="success" role="status">{message}</p>}
        <button className="button" type="submit">{token ? "Reset password" : "Send reset link"}</button>
      </form></section>
    </Layout>
  );
}

function OrganizationPublicPage() {
  const { orgId = "" } = useParams();
  const organizationQuery = useQuery<PublicOrganizationSummary>({
    queryKey: ["public-organization", orgId],
    queryFn: async () => (await api.get(`/organizations/${orgId}/public`)).data,
    enabled: Boolean(orgId),
  });
  const organization = organizationQuery.data;
  const website = safeExternalUrl(organization?.website);
  return (
    <Layout>
      <section className="page public-organization-page">
        {organizationQuery.isLoading && <p>Loading organization…</p>}
        {organizationQuery.error && <p className="error" role="alert">{apiError(organizationQuery.error, "Organization profile is unavailable.")}</p>}
        {organization && <article className="card organization-profile-card">
          <div className="directory-identity"><Avatar name={organization.display_name} src={organization.logo_url} size="large" /><div><span className={`status ${organization.verification_status}`}>{organization.verification_status}</span><h1>{organization.display_name}</h1></div></div>
          {organization.industry && <p>{organization.industry}</p>}
          {organization.description && <p className="muted">{organization.description}</p>}
          {organization.country && <p>{organization.country}</p>}
          {organization.address && <p>{organization.address}</p>}
          {website && <a href={website} target="_blank" rel="noreferrer">Visit organization website</a>}
          <p className="public-label"><ShieldCheck size={17} /> Organization profiles are always public on OfferTrust.</p>
        </article>}
      </section>
    </Layout>
  );
}

function OrganizationSettingsPage() {
  const organizationsQuery = useQuery<OrganizationSummary[]>({
    queryKey: ["my-organizations"],
    queryFn: async () => (await api.get("/organizations/mine")).data,
  });
  const [selectedId, setSelectedId] = React.useState("");
  const [form, setForm] = React.useState<OrganizationFormData | null>(null);
  const [creating, setCreating] = React.useState(false);
  const [message, setMessage] = React.useState("");
  const [error, setError] = React.useState("");
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    if (!organizationsQuery.data?.length) return;
    const selected = organizationsQuery.data.find((org) => org.id === selectedId) || organizationsQuery.data[0];
    setSelectedId(selected.id);
    setForm(organizationFormData(selected));
  }, [organizationsQuery.data, selectedId]);

  async function saveOrganization(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!form) return;
    setError("");
    setMessage("");
    setSaving(true);
    try {
      if (creating) {
        const { data } = await api.post<OrganizationSummary>("/organizations", {
          legal_name: form.legal_name,
          display_name: form.display_name,
          website: form.website || null,
          industry: form.industry || null,
          description: form.description || null,
          country: form.country || null,
        });
        setCreating(false);
        const refreshed = await organizationsQuery.refetch();
        const createdOrganization = refreshed.data?.find((org) => org.id === data.id);
        setSelectedId(data.id);
        if (createdOrganization) setForm(organizationFormData(createdOrganization));
      } else {
        await api.patch(`/organizations/${selectedId}`, {
          display_name: form.display_name,
          website: form.website || null,
          industry: form.industry || null,
          description: form.description || null,
          country: form.country || null,
          address: form.address || null,
        });
      }
      if (!creating) await organizationsQuery.refetch();
      setMessage("Organization profile saved.");
    } catch (saveError: unknown) {
      setError(apiError(saveError, "Unable to save the organization profile."));
    } finally {
      setSaving(false);
    }
  }

  async function uploadLogo(file?: File) {
    if (!file || !selectedId || creating) return;
    const body = new FormData();
    body.append("file", file);
    try {
      await api.post(`/organizations/${selectedId}/logo`, body);
      await organizationsQuery.refetch();
      setMessage("Organization logo updated.");
    } catch (logoError: unknown) {
      setError(apiError(logoError, "Unable to upload this logo. Use a JPEG, PNG, or WebP under 5 MB."));
    }
  }

  async function removeLogo() {
    if (!selectedId) return;
    try {
      await api.delete(`/organizations/${selectedId}/logo`);
      await organizationsQuery.refetch();
      setMessage("Organization logo removed.");
    } catch (logoError: unknown) {
      setError(apiError(logoError, "Unable to remove the organization logo."));
    }
  }

  if (organizationsQuery.isLoading) return <Layout><section className="page"><p>Loading organization settings…</p></section></Layout>;
  if (organizationsQuery.error) {
    return <Layout><section className="page"><p className="error" role="alert">{apiError(organizationsQuery.error, "Recruiter access is required to manage an organization.")}</p></section></Layout>;
  }
  if (!form) {
    return (
      <Layout><section className="page">
        <span className="eyebrow">Company presence</span><h1>Organization profile</h1>
        <section className="card organization-form-card"><p className="muted">Create a public organization profile to manage your company details and recruiter membership.</p>
          <form className="profile-form" onSubmit={(event) => {
            event.preventDefault();
            const formData = new FormData(event.currentTarget);
            setForm({
              legal_name: String(formData.get("legal_name") || ""),
              display_name: String(formData.get("display_name") || ""),
              website: String(formData.get("website") || ""),
              industry: String(formData.get("industry") || ""),
              description: "",
              country: "",
              address: "",
            });
            setCreating(true);
          }}>
            <div className="form-grid">
              <label>Legal name<input name="legal_name" required minLength={2} maxLength={255} /></label>
              <label>Public display name<input name="display_name" required minLength={2} maxLength={255} /></label>
              <label>Website<input name="website" type="url" /></label>
              <label>Industry<input name="industry" maxLength={100} /></label>
            </div>
            <button className="button" type="submit">Continue to organization settings</button>
          </form>
        </section>
      </section></Layout>
    );
  }

  return (
    <Layout>
      <section className="page">
        <div className="page-heading"><div><span className="eyebrow">Company presence</span><h1>Organization settings</h1></div><Link to={`/organizations/${selectedId}`} className="button secondary">View public page</Link></div>
        <div className="organization-layout">
          <aside className="card organization-picker">
            <label>Organization
              <select value={selectedId} onChange={(event) => {
                setSelectedId(event.target.value);
                const next = organizationsQuery.data?.find((org) => org.id === event.target.value);
                if (next) setForm(organizationFormData(next));
              }}>
                {organizationsQuery.data?.map((organization) => <option key={organization.id} value={organization.id}>{organization.display_name}</option>)}
              </select>
            </label>
            <button className="button secondary" type="button" onClick={() => {
              setForm({ legal_name: "", display_name: "", website: "", industry: "", description: "", country: "", address: "" });
              setCreating(true);
            }}>Add organization</button>
            <p className="public-label"><ShieldCheck size={17} /> Organization details are public by design.</p>
          </aside>
          <section className="card organization-form-card">
            <div className="directory-identity"><Avatar name={form.display_name || form.legal_name} src={form.logo_url} size="large" /><div><h2>{form.display_name || "New organization"}</h2><span className={`status ${form.verification_status || "pending"}`}>{form.verification_status || "pending verification"}</span></div></div>
            {!creating && <div className="photo-actions">
              <label className="button secondary file-button">Update logo<input type="file" accept="image/jpeg,image/png,image/webp" aria-label="Upload organization logo" onChange={(event) => uploadLogo(event.currentTarget.files?.[0])} /></label>
              {form.logo_url && <button className="text-button" type="button" onClick={removeLogo}>Remove logo</button>}
            </div>}
            <form className="profile-form" onSubmit={saveOrganization}>
              <div className="form-grid">
                {creating && <label>Legal name<input value={form.legal_name || ""} onChange={(event) => setForm({ ...form, legal_name: event.target.value })} required minLength={2} maxLength={255} /></label>}
                <label>Public display name<input value={form.display_name || ""} onChange={(event) => setForm({ ...form, display_name: event.target.value })} required minLength={2} maxLength={255} /></label>
                <label>Website<input type="url" value={form.website || ""} onChange={(event) => setForm({ ...form, website: event.target.value })} /></label>
                <label>Industry<input value={form.industry || ""} maxLength={100} onChange={(event) => setForm({ ...form, industry: event.target.value })} /></label>
                <label>Country<input value={form.country || ""} maxLength={100} onChange={(event) => setForm({ ...form, country: event.target.value })} /></label>
                <label>Office address<input value={form.address || ""} onChange={(event) => setForm({ ...form, address: event.target.value })} /></label>
                <label className="full-width">About the organization<textarea rows={4} value={form.description || ""} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
              </div>
              {error && <p className="error" role="alert">{error}</p>}{message && <p className="success" role="status">{message}</p>}
              <button className="button" type="submit" disabled={saving}>{saving ? "Saving…" : "Save organization profile"}</button>
            </form>
          </section>
        </div>
      </section>
    </Layout>
  );
}

function PublicOfferVerification() {
  const [params] = useSearchParams();
  const identifier = params.get("id") || "";
  const { data, isLoading, error } = useQuery({
    queryKey: ["publicOffer", identifier],
    queryFn: async () => (await api.get(`/offers/public/${encodeURIComponent(identifier)}`)).data,
    enabled: Boolean(identifier),
  });

  return (
    <Layout>
      <section className="auth">
        <div className="verification-card">
          <span className="eyebrow">Public verification</span>
          {!identifier && <p className="error">Missing offer identifier.</p>}
          {isLoading && <p>Checking offer…</p>}
          {error && <p className="error">{apiError(error, "This offer verification record was not found.")}</p>}
          {data && (
            <>
              <h1>{data.issuing_organization}</h1>
              <p><strong>Offer ID:</strong> {data.offer_id}</p>
              <p><strong>Status:</strong> {data.verification_status}</p>
              {data.issue_date && <p><strong>Issue date:</strong> {data.issue_date}</p>}
            </>
          )}
        </div>
      </section>
    </Layout>
  );
}

function VerifyEmail() {
  const [params] = useSearchParams();
  const [status, setStatus] = React.useState<"loading" | "success" | "error">("loading");
  const [message, setMessage] = React.useState("Verifying your email…");

  React.useEffect(() => {
    const token = params.get("token");
    if (!token) {
      setStatus("error");
      setMessage("This verification link is missing a token.");
      return;
    }
    api.post("/auth/verify-email", { token })
      .then(() => {
        setStatus("success");
        setMessage("Email verified successfully. You can now sign in.");
      })
      .catch((error) => {
        setStatus("error");
        setMessage(apiError(error, "This verification link is invalid or has expired."));
      });
  }, [params]);

  return (
    <Layout>
      <section className="auth">
        <div className="verification-card" aria-live="polite">
          <h1>Email verification</h1>
          {status === "loading" && <p>{message}</p>}
          {status === "success" && <p className="success">{message}</p>}
          {status === "error" && <p className="error">{message}</p>}
          {status !== "loading" && <Link className="button" to="/login">Continue to sign in</Link>}
        </div>
      </section>
    </Layout>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/discover" element={<Discover />} />
          <Route path="/jobs" element={<Jobs />} />
          <Route path="/updates" element={<UpdatesPage />} />
          <Route path="/offers" element={<Offers />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/settings" element={<AccountSettingsPage />} />
          <Route path="/reset-password" element={<PasswordResetPage />} />
          <Route path="/people/:userId" element={<PublicProfilePage />} />
          <Route path="/organizations/manage" element={<OrganizationSettingsPage />} />
          <Route path="/organizations/:orgId" element={<OrganizationPublicPage />} />
          <Route path="/verify-offer" element={<PublicOfferVerification />} />
          <Route path="/login" element={<AuthPage mode="login" />} />
          <Route path="/register" element={<AuthPage mode="register" />} />
          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
