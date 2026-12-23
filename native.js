import { TextToSpeech } from '@capacitor-community/text-to-speech';
import { LocalNotifications } from '@capacitor/local-notifications';
import { Share } from '@capacitor/share';
import { Filesystem, Directory } from '@capacitor/filesystem';
import { MediaSession } from '@jofr/capacitor-media-session';
window.Native = { TextToSpeech, LocalNotifications, Share, Filesystem, Directory, MediaSession };
