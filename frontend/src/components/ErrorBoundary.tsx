import React from "react";

interface ErrorBoundaryProps {
  children: React.ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, errorMessage: "" };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      errorMessage: error.message || "An unexpected UI error occurred.",
    };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    console.error("Paytm Galla UI ErrorBoundary caught:", error, info.componentStack);
  }

  handleReload = (): void => {
    this.setState({ hasError: false, errorMessage: "" });
    if (typeof window !== "undefined") {
      window.location.reload();
    }
  };

  render(): React.ReactNode {
    if (this.state.hasError) {
      return (
        <div className="min-h-[60vh] flex items-center justify-center p-6 bg-[#F5F7FA]">
          <div className="max-w-md w-full rounded-2xl bg-white border border-slate-200 shadow-sm p-6 text-center space-y-4">
            <div className="mx-auto w-12 h-12 rounded-xl bg-[#EEF7FD] text-[#002970] flex items-center justify-center font-extrabold text-lg">
              !
            </div>
            <div className="space-y-1">
              <h2 className="text-base font-extrabold text-[#002970]">
                Paytm Galla Workspace Recovery
              </h2>
              <p className="text-xs text-slate-600">
                The workspace encountered a rendering issue. Your ledger and audit data remain safely persisted.
              </p>
            </div>
            {this.state.errorMessage && (
              <p className="text-[11px] font-mono text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2 break-words">
                {this.state.errorMessage}
              </p>
            )}
            <button
              type="button"
              onClick={this.handleReload}
              className="w-full py-2.5 px-4 rounded-xl bg-[#002970] hover:bg-[#001d52] text-white text-xs font-extrabold transition"
            >
              Reload Workspace
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
