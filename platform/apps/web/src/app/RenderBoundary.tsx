import { Component, type ErrorInfo, type ReactNode } from "react";

// Keeps a failure while drawing one page from blanking the whole app: says what happened
// and lets the person try again.
export class RenderBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("render failed", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="render-error" role="alert">
        <h2>This page could not be drawn</h2>
        <p>Your documents are safe: nothing was changed. Reload the page to try again.</p>
        <pre>{this.state.error.message}</pre>
        <button type="button" className="button" onClick={() => this.setState({ error: null })}>
          Try again
        </button>
      </div>
    );
  }
}
