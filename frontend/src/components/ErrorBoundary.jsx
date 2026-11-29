import { Component } from 'react'

/**
 * Contains a render crash, so one broken part can't take down the page.
 * fallback: a node, or a function given { reset } to let the reader try again.
 * (React only supports this as a class component.)
 */
export class ErrorBoundary extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(error) {
    console.error('Part of the page failed to display:', error)
  }

  reset = () => this.setState({ failed: false })

  render() {
    if (!this.state.failed) return this.props.children
    const { fallback = null } = this.props
    return typeof fallback === 'function' ? fallback({ reset: this.reset }) : fallback
  }
}
