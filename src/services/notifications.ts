/**
 * Push notifications: registers this browser's Firebase Cloud Messaging token.
 * The settings themselves go through src/api/notifications.ts.
 */

import type { Messaging } from 'firebase/messaging';
import { api } from '../api/api';
import { getFirebaseVapidKey } from '../config/env';
import { loadFirebaseMessagingBundle } from './lazyFirebase';
import { logger } from '../utils/logger';


let messaging: Messaging | null = null;
let messagingModuleRef: typeof import('firebase/messaging') | null = null;

const ensureMessagingBundle = async () => {
  if (!messaging || !messagingModuleRef) {
    const bundle = await loadFirebaseMessagingBundle();
    messaging = bundle.firebaseMessaging;
    messagingModuleRef = bundle.messagingModule;
  }

  return {
    messagingInstance: messaging as Messaging,
    messagingModule: messagingModuleRef!,
  };
};

// Heuristic validation for a base64url-encoded VAPID public key
function isLikelyVapidKey(key?: string | null): boolean {
  if (!key) return false;
  // Typical VAPID keys are long base64url strings (~80+ chars) comprised of A-Z, a-z, 0-9, - and _
  return /^[A-Za-z0-9_-]{80,}$/.test(key);
}

/**
 * Initialize Firebase Cloud Messaging
 */
export async function initializeMessaging() {
  try {
    // Skip Firebase Messaging initialization in development if there are permission issues
    if (import.meta.env.DEV) {
      logger.debug('📱 Firebase Messaging initialization skipped in development mode');
      return;
    }

    const { messagingInstance, messagingModule } = await ensureMessagingBundle();
    messaging = messagingInstance;
    logger.debug('📱 Firebase Messaging initialized');

    // Do not request permission here; UI handles permission flow.
    if (Notification.permission !== 'granted') {
      logger.debug('ℹ️ Notification permission not granted yet; skipping token fetch');
      return;
    }

    const vapidKey = getFirebaseVapidKey();
    if (!isLikelyVapidKey(vapidKey)) {
      logger.warn('⚠️ Missing or invalid VAPID key; skipping FCM token initialization');
      return;
    }

    const fcmToken = await messagingModule.getToken(messagingInstance, { vapidKey: vapidKey as string });
    if (fcmToken) {
      logger.debug('📱 FCM Token:', fcmToken);
      // Save token to backend
      await saveFCMToken(fcmToken);
    }
  } catch (error) {
    logger.error('Failed to initialize messaging:', error);
  }
}

/**
 * Save FCM token to backend
 */
async function saveFCMToken(token: string) {
  try {
    await api.post('/api/v1/notifications/fcm-token', { fcmToken: token });
    logger.debug('💾 FCM token saved to backend');
  } catch (error) {
    logger.error('Failed to save FCM token:', error);
  }
}
