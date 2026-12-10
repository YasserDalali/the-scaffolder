import Mixpanel from "mixpanel";

const token = process.env.MIXPANEL_TOKEN;

/**
 * One client for the process. Without a token every call is a no-op, so a
 * laptop and a test run never fail because analytics is not configured.
 */
class AnalyticsService {
  private static client: Mixpanel.Mixpanel | null = token ? Mixpanel.init(token) : null;

  static get enabled(): boolean {
    return AnalyticsService.client !== null;
  }

  static track(distinctId: string, event: string, properties: Record<string, unknown> = {}): void {
    AnalyticsService.client?.track(event, { distinct_id: distinctId, ...properties });
  }

  static identify(distinctId: string, traits: Record<string, unknown> = {}): void {
    AnalyticsService.client?.people.set(distinctId, traits);
  }

  static flush(): void {
    // mixpanel batches events; flush before a short-lived process exits
    (AnalyticsService.client as unknown as { flush?: () => void } | null)?.flush?.();
  }
}

export default AnalyticsService;
