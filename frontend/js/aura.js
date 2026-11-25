// InstaVibe — Aura Palette Keyed to Archetypes — UI/UX v2.1 §4.2

export const AURA_PALETTE = {
  main_character: { from: '#FF4D8D', to: '#FFB36B' },
  chaos_gremlin: { from: '#C6FF3D', to: '#FF3D81' },
  hashtag_hoarder: { from: '#3DE7FF', to: '#7C5CFF' },
  caption_novelist: { from: '#F4E3B1', to: '#C98B4B' },
  one_emoji_philosopher: { from: '#FFFFFF', to: '#8E8EA0' },
  reel_addict: { from: '#FF3D3D', to: '#FF9A3D' },
  photo_dump_poet: { from: '#FFB3C7', to: '#A78BFA' },
  aesthetic_overthinker: { from: '#7C5CFF', to: '#FF8AD8' },
  consistency_machine: { from: '#34E0A1', to: '#2B7BFF' },
  lurker_with_receipts: { from: '#2A2F45', to: '#6C7BD1' },
  mystery_box: { from: '#1A1A2E', to: '#7A3CFF' },
  wholesome_menace: { from: '#FFE066', to: '#FF8FA3' },
};

export const AURA_MAP = AURA_PALETTE;

export function getAuraGradient(archetypeKey) {
  const normalizedKey = (archetypeKey || '').toLowerCase().replace(/^the_/, '');
  const aura = AURA_PALETTE[normalizedKey] || AURA_PALETTE[archetypeKey] || { from: '#7C5CFF', to: '#FF8AD8' };
  return `linear-gradient(135deg, ${aura.from}, ${aura.to})`;
}
