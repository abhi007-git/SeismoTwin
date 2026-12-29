import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = {
    hasError: false,
    message: "",
  };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error?.message || "Unexpected rendering error occurred.",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Observatory module error boundary caught:", error, info.componentStack);
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div className="st-boundary-fallback" role="alert">
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <AlertTriangle size={20} aria-hidden="true" />
            <h2 style={{ margin: 0, fontSize: "1.1rem" }}>
              Workspace view failed to render
            </h2>
          </div>
          <p style={{ margin: 0, fontSize: "0.88rem", opacity: 0.9 }}>
            {this.state.message}
          </p>
          <div>
            <button
              type="button"
              className="st-btn-ghost"
              onClick={() => this.setState({ hasError: false, message: "" })}
            >
              <RotateCcw size={14} aria-hidden="true" />
              <span>Retry view</span>
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
