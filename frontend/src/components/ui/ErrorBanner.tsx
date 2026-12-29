import { AlertTriangle, RefreshCw, ServerCrash, WifiOff } from "lucide-react";
import { useReducedMotion } from "motion/react";

export interface ErrorBannerProps {
  statusCode?: number | null;
  message: string;
  loading?: boolean;
  onRetry?: () => void;
  className?: string;
}

interface ErrorPresentation {
  title: string;
  detail: string;
  retryable: boolean;
  variantClass: string;
  kind: "unconfigured-503" | "bad-gateway-502" | "timeout-504" | "http-error" | "network-error";
}

function classifyError(
  statusCode: number | null | undefined,
  rawMessage: string,
): ErrorPresentation {
  const trimmed = rawMessage.trim();

  if (statusCode === 503) {
    const mentionsBackendUrl = /FASTAPI_BACKEND_URL/i.test(trimmed);
    if (mentionsBackendUrl) {
      const baseDetail = trimmed
        ? trimmed
        : "FastAPI research backend is not configured.";
      return {
        title: "FastAPI Research Backend Not Configured (503)",
        detail: `${baseDetail} Configure FASTAPI_BACKEND_URL on the server to connect the Python FastAPI service. No synthetic fallback data is shown.`.trim(),
        retryable: false,
        variantClass: "st-error-503",
        kind: "unconfigured-503",
      };
    }

    const baseDetail = trimmed
      ? trimmed
      : "The FastAPI research backend service is currently unavailable.";
    return {
      title: "Backend Unavailable (HTTP 503)",
      detail: `${baseDetail} Verify the FastAPI service is healthy and reachable, then retry.`.trim(),
      retryable: true,
      variantClass: "st-error-http",
      kind: "http-error",
    };
  }

  if (statusCode === 502) {
    const baseDetail = trimmed
      ? trimmed
      : "Upstream FastAPI backend returned an invalid gateway response.";
    return {
      title: "Upstream FastAPI Bad Gateway (502)",
      detail: `${baseDetail} Verify the FastAPI upstream service is healthy and reachable, then retry.`.trim(),
      retryable: true,
      variantClass: "st-error-502",
      kind: "bad-gateway-502",
    };
  }

  if (statusCode === 504) {
    const baseDetail = trimmed
      ? trimmed
      : "Upstream FastAPI request exceeded the server proxy timeout.";
    return {
      title: "Upstream FastAPI Request Timed Out (504)",
      detail: `${baseDetail} The FastAPI service did not finish responding within the proxy timeout window.`.trim(),
      retryable: true,
      variantClass: "st-error-504",
      kind: "timeout-504",
    };
  }

  if (statusCode === 404) {
    const baseDetail = trimmed
      ? trimmed
      : "The requested /api/v1 endpoint was not found.";
    return {
      title: "Backend API Not Connected (HTTP 404)",
      detail: `${baseDetail} If deployed on Vercel or a static host, set VITE_API_BASE_URL to your live FastAPI backend URL (without /api/v1) and redeploy. For local use, start FastAPI on http://127.0.0.1:8000 and restart the dev server.`.trim(),
      retryable: true,
      variantClass: "st-error-http",
      kind: "http-error",
    };
  }

  if (typeof statusCode === "number") {
    const baseDetail = trimmed
      ? trimmed
      : "The FastAPI backend returned an unexpected error status.";
    return {
      title: `Backend Telemetry Error (HTTP ${statusCode})`,
      detail: `${baseDetail} Ensure the FastAPI backend server is configured and reachable.`.trim(),
      retryable: true,
      variantClass: "st-error-http",
      kind: "http-error",
    };
  }

  const baseDetail = trimmed
    ? trimmed
    : "Unable to connect to the SeismoTwin server.";
  return {
    title: "Network Connection Error",
    detail: `${baseDetail} Check network connectivity to the SeismoTwin server and try again.`.trim(),
    retryable: true,
    variantClass: "st-error-network",
    kind: "network-error",
  };
}

export function ErrorBanner({
  statusCode = null,
  message,
  loading = false,
  onRetry,
  className = "",
}: ErrorBannerProps) {
  const shouldReduceMotion = useReducedMotion();
  const presentation = classifyError(statusCode, message);

  const Icon =
    presentation.kind === "network-error"
      ? WifiOff
      : presentation.kind === "unconfigured-503"
        ? ServerCrash
        : AlertTriangle;

  return (
    <div
      className={[
        "api-error-banner",
        "st-error-banner",
        presentation.variantClass,
        className,
      ]
        .filter(Boolean)
        .join(" ")}
      role="alert"
      data-error-kind={presentation.kind}
    >
      <Icon size={18} aria-hidden="true" />
      <div className="api-error-copy">
        <strong>{presentation.title}</strong>
        <span>{presentation.detail}</span>
      </div>
      {presentation.retryable && onRetry && (
        <button
          type="button"
          className="retry-button"
          onClick={onRetry}
          disabled={loading}
        >
          <RefreshCw
            size={13}
            className={loading && !shouldReduceMotion ? "spin" : ""}
            aria-hidden="true"
          />
          <span>{loading ? "Retrying…" : "Retry"}</span>
        </button>
      )}
    </div>
  );
}
