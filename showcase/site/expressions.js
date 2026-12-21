// Every expression is a mix of small shapes: brows, lids, eyes, the line of the mouth, marks. LR stands for both sides.
const both = (o) => { const r = {}; for (const [k, v] of Object.entries(o)) { if (k.endsWith('_LR')) { r[k.slice(0, -2) + 'L'] = v; r[k.slice(0, -2) + 'R'] = v; } else r[k] = v; } return r; };
const E = (id, name, group, shapes, more = {}) => ({ id, name, group, shapes: both(shapes), ...more });

export const EXPRESSIONS = [
  E('rest', 'Resting', 'Everyday', {}),
  E('smile', 'Smile', 'Everyday', { mouth_smile_LR: 1, brow_up_LR: 0.25, eye_squint_LR: 0.35 }),
  E('grin', 'Big grin', 'Everyday', { mouth_grin: 1, brow_up_LR: 0.4, eye_squint_LR: 0.45 }, { ears: 'up' }),
  E('happy', 'Beaming', 'Everyday', { eye_happy_LR: 1, mouth_happy: 1, brow_up_LR: 0.6, mark_blush: 0.7 }, { ears: 'up' }),
  E('laugh', 'Laughing', 'Everyday', { eye_happy_LR: 1, mouth_laugh: 1, brow_up_LR: 0.8, mark_blush: 0.6, mark_well: 0.55 }, { ears: 'back', shake: 1 }),
  E('wink', 'Wink', 'Everyday', { eye_happy_L: 1, mouth_grin: 0.75, brow_up_R: 0.7, brow_down_L: 0.3, mark_blush: 0.4, iris_sparkle_R: 1 }, { ears: 'tilt', marks: ['spark'] }),
  E('gentle', 'Gentle', 'Everyday', { eye_half_LR: 0.4, eye_sad_LR: 0.25, mouth_smile_LR: 0.75, brow_worry_LR: 0.35, mark_blush: 0.4 }),

  E('smug', 'Smug', 'Cheeky', { eye_smug_LR: 1, mouth_cat: 1, mouth_smile_LR: 0.5, brow_up_L: 0.7, brow_flat_R: 0.6, brow_down_R: 0.25 }, { ears: 'tilt' }),
  E('smirk', 'Smirk', 'Cheeky', { eye_smug_LR: 0.75, mouth_smile_L: 1.4, mouth_side_L: 0.7, brow_up_L: 0.8, brow_angry_R: 0.35, mouth_fang: 1 }),
  E('tease', 'Tongue out', 'Cheeky', { eye_happy_R: 1, mouth_smile_LR: 0.9, mouth_tongue: 1, brow_up_LR: 0.5, mark_hatch: 1 }, { ears: 'tilt' }),
  E('cat', 'Got an idea', 'Cheeky', { mouth_cat: 1, iris_sparkle_LR: 1, eye_wide_LR: 0.4, brow_up_LR: 0.6, mark_blush: 0.5 }, { ears: 'up', marks: ['bulb'] }),
  E('evil', 'Scheming', 'Cheeky', { eye_angry_LR: 0.9, iris_small_LR: 0.5, mouth_laugh: 0.62, mouth_fang: 1, brow_angry_LR: 0.9, mark_gloom: 0.45 }, { ears: 'back' }),

  E('love', 'Smitten', 'Drawn', { eye_heart_LR: 1, mouth_happy: 1, brow_worry_LR: 0.7, mark_blush: 1, mark_hatch: 1 }, { ears: 'up', marks: ['hearts'] }),
  E('starry', 'Starstruck', 'Drawn', { eye_star_LR: 1, eye_wide_LR: 0.6, mouth_laugh: 0.7, brow_up_LR: 1, mark_blush: 0.6 }, { ears: 'up', marks: ['spark'] }),
  E('dizzy', 'Dizzy', 'Drawn', { eye_swirl_LR: 1, mouth_wavy: 1.2, brow_worry_LR: 1, mark_hatch: 0.8 }, { ears: 'droop', marks: ['stars'], sway: 1, spin: 1 }),
  E('squeeze', 'Eek!', 'Drawn', { eye_cross_LR: 1, mouth_shout: 0.75, brow_sad_LR: 0.7, mark_flush: 0.6 }, { ears: 'droop', marks: ['sweat'] }),
  E('blank', 'Blank', 'Drawn', { eye_dot_LR: 1, mouth_pout: 1, brow_up_LR: 0.6 }, { ears: 'up', marks: ['sweat'] }),
  E('shock', 'Horrified', 'Drawn', { eye_wide_LR: 1, iris_small_LR: 1, iris_dull_LR: 1, mouth_shout: 0.55, mouth_wavy: 0.55, brow_sad_LR: 0.8, mark_gloom: 1 }, { ears: 'droop' }),
  E('ko', 'Knocked out', 'Drawn', { eye_ex_LR: 1, mouth_wavy: 0.6, mouth_tongue: 1, brow_worry_LR: 0.5, mark_drool: 0 }, { ears: 'droop', marks: ['stars'] }),

  E('shy', 'Flustered', 'Feelings', { eye_wide_LR: 0.3, eye_sad_LR: 0.4, look_L: 0.75, look_D: 0.5, mouth_wavy: 1, brow_sad_LR: 1, mark_flush: 1, mark_hatch: 1 }, { ears: 'droop', marks: ['steam'] }),
  E('sad', 'Sad', 'Feelings', { eye_sad_LR: 1, mouth_frown: 0.9, brow_sad_LR: 1, look_D: 0.5, iris_big_LR: 0.6 }, { ears: 'droop' }),
  E('teary', 'Holding it in', 'Feelings', { eye_sad_LR: 0.7, eye_wide_LR: 0.3, iris_sparkle_LR: 1, mouth_wavy: 1, mouth_pout: 0.4, brow_sad_LR: 1.1, mark_well: 1, mark_flush: 0.5 }, { ears: 'droop', wobble: 1 }),
  E('cry', 'Sobbing', 'Feelings', { eye_blink_LR: 1, mouth_shout: 1, brow_sad_LR: 1.2, mark_stream: 1, mark_flush: 0.5 }, { ears: 'droop', shake: 0.6 }),
  E('angry', 'Angry', 'Feelings', { eye_angry_LR: 1, mouth_grit: 1, brow_angry_LR: 1, iris_small_LR: 0.25 }, { ears: 'back', marks: ['vein'] }),
  E('pout', 'Pouting', 'Feelings', { eye_angry_LR: 0.45, look_R: 0.8, mouth_pout: 1, cheek_puff: 1, brow_angry_LR: 0.7, mark_blush: 0.9 }, { ears: 'back', marks: ['steam'] }),
  E('gasp', 'Surprised', 'Feelings', { eye_wide_LR: 1, iris_small_LR: 0.35, mouth_gasp: 1, brow_up_LR: 1.2 }, { ears: 'up', marks: ['bang'] }),
  E('confused', 'Confused', 'Feelings', { eye_squint_R: 0.8, eye_wide_L: 0.5, mouth_flat: 0.6, mouth_side_R: 0.8, brow_up_L: 1, brow_angry_R: 0.7 }, { ears: 'tilt', marks: ['query'] }),
  E('deadpan', 'Unimpressed', 'Feelings', { eye_smug_LR: 1.0, iris_dull_LR: 1, mouth_flat: 1.1, brow_flat_LR: 1, brow_down_LR: 0.3 }, { ears: 'droop' }),
  E('sleepy', 'Dozing off', 'Feelings', { eye_blink_L: 1, eye_blink_R: 0.93, mouth_gasp: 0.45, brow_up_LR: 0.5, mark_drool: 1 }, { ears: 'droop', marks: ['zzz'], nod: 1 }),
];
export const byId = Object.fromEntries(EXPRESSIONS.map((e) => [e.id, e]));
export const VISEMES = ['pp', 'ff', 'th', 'dd', 'kk', 'ch', 'ss', 'nn', 'rr', 'aa', 'e', 'ih', 'oh', 'ou'];
