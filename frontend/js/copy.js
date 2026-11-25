// InstaVibe — Copy and Voice Strings — UI/UX v2.1 §6, §7.1, §11

export const COPY = {
  brand: 'InstaVibe',
  taglineHead: 'Your grid,',
  cycleWords: ['developed.', 'exposed.', 'roasted.'],
  inputPlaceholder: 'username or link',
  developBtn: 'Develop it',
  developingBtn: 'Developing...',
  yourRolls: 'YOUR ROLLS',
  publicInfoNotice: 'Public info only.',
  privacySheetTitle: 'Privacy & Data',
  privacyPoints: [
    'Public data only. We never ask for your Instagram password or cookies.',
    'No follower, following, or commenter usernames are ever stored.',
    'Scans expire automatically in 30 days. You can delete your profile anytime.',
  ],
  removeDataBtn: 'Remove my data',
  settingsTitle: 'Settings',
  themes: {
    dark: 'Darkroom',
    paper: 'Paper',
    auto: 'Auto',
  },
  errors: {
    emptyHandle: 'Enter an Instagram username or URL',
    invalidHandle: 'Check that handle. Numbers, letters, underscores, and dots only.',
    networkError: 'Network hiccup. Please check your connection.',
    dailyLimit: 'Daily limit reached for today. Resets at UTC midnight.',
    generic: 'Something slipped. Please try again.',
  },
  stages: {
    resolve_profile: ['Finding @{user}', 'Locating the grid', 'Scanning the handle'],
    collect_posts: ['Reading the grid', 'Sampling recent drops', 'Loading visual frames'],
    collect_comments: ['Checking the comments', 'Gathering mutuals', 'Reading the crowd'],
    collect_tagged: ['Seeing who tags you', 'Checking the mentions', 'Scanning tagged frames'],
    derive: ['Counting things', 'Measuring the rhythm', 'Synthesizing patterns'],
    statistics: ['Doing the math', 'Computing benchmarks', 'Running the numbers'],
    ai_analysis: ['Writing it up', 'Curating the tea', 'Preparing the roll'],
    finalize: ['Writing it up', 'Curating the tea', 'Preparing the roll'],
    analysis_complete: ['Wrapping up the report', 'Finalizing your vibe'],
    completed: ['Wrapping up the report', 'Finalizing your vibe'],
  },
};

export async function copyToClipboard(text) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
    const textArea = document.createElement('textarea');
    textArea.value = text;
    textArea.style.position = 'fixed';
    textArea.style.opacity = '0';
    document.body.appendChild(textArea);
    textArea.select();
    const successful = document.execCommand('copy');
    document.body.removeChild(textArea);
    return successful;
  } catch {
    return false;
  }
}
