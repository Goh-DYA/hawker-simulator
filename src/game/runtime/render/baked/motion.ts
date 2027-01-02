/**
 * Smooth motion between simulation steps.
 *
 * The simulation moves people ten times a second. A track remembers where a person was at the last
 * two updates, so every display frame can draw them part way between, one step behind the
 * simulation. At high game speed one update covers several steps, and the walk stays just as even.
 * It also measures the ground they have covered, which picks the walking frame: feet move with the
 * floor at any speed instead of sliding over it.
 */

/** Ground covered by one full walking cycle (two steps) of an average person, in tiles. */
export const WALK_CYCLE_TILES = 0.82;
/** Drawings in a walking cycle. */
export const WALK_FRAMES = 12;
/** How far to the left of their path people keep, so those walking opposite ways pass clear. */
const KEEP_LEFT_TILES = 0.17;
/** Share of the way to their new side a walker moves each step. */
const SIDE_STEP_SHARE = 0.25;
/** A jump longer than this between two updates is a teleport, not a walk. */
const MAX_STRIDE_TILES = 1.6;
/** More ground than anyone walks in one step, which long updates are allowed for each of theirs. */
const MAX_PACE_TILES = 0.25;

/** A position on the floor, in tiles. */
export interface FloorPoint {
  readonly x: number;
  readonly y: number;
}

/** Where to draw someone in this display frame. */
export interface MotionSample extends FloorPoint {
  /** Ground walked so far, in tiles, which {@link walk_frame} turns into a drawing. */
  readonly covered: number;
}

/**
 * Chooses the walking drawing for the ground walked, so a planted foot stays where it landed.
 *
 * @param covered - Ground walked, in tiles.
 * @param cycle - Ground one full cycle of this person covers, in tiles.
 * @returns The drawing's index.
 */
export function walk_frame(covered: number, cycle: number = WALK_CYCLE_TILES): number {
  return Math.floor((covered / cycle) * WALK_FRAMES) % WALK_FRAMES;
}

interface Track {
  from: FloorPoint;
  to: FloorPoint;
  covered_from: number;
  covered_to: number;
  side: FloorPoint;
  seen: number;
}

/**
 * Motion tracks of everyone in the hall.
 */
export class MotionTracks {
  private readonly tracks = new Map<string, Track>();
  private round = 0;
  private steps = 1;

  /**
   * Starts a round of updates: tracks nobody updates before {@link end_update} are dropped.
   *
   * @param steps - Simulation steps since the last round.
   */
  begin_update(steps: number): void {
    this.round += 1;
    this.steps = steps;
  }

  /**
   * Tells whether someone has a track yet.
   *
   * @param id - The person.
   * @returns True once {@link update} has recorded them.
   */
  has(id: string): boolean {
    return this.tracks.has(id);
  }

  /**
   * Records where someone is now.
   *
   * @param id - The person.
   * @param at - Their position on the floor.
   * @param phase - A fixed offset into the walking cycle, so a crowd does not march in step.
   */
  update(id: string, at: FloorPoint, phase: number): void {
    const track = this.tracks.get(id);
    if (!track) {
      this.tracks.set(id, {
        from: at,
        to: at,
        covered_from: phase,
        covered_to: phase,
        side: { x: 0, y: 0 },
        seen: this.round,
      });
      return;
    }
    const previous = { x: track.to.x - track.side.x, y: track.to.y - track.side.y };
    const dx = at.x - previous.x;
    const dy = at.y - previous.y;
    const distance = Math.hypot(dx, dy);
    track.seen = this.round;
    if (distance > Math.max(MAX_STRIDE_TILES, MAX_PACE_TILES * this.steps)) {
      track.side = { x: 0, y: 0 };
      track.from = at;
      track.to = at;
      return;
    }
    // Left of the heading, with y pointing down: turn (dx, dy) a quarter anticlockwise.
    const is_moving = distance > 0.001;
    const goal = is_moving
      ? { x: (dy / distance) * KEEP_LEFT_TILES, y: (-dx / distance) * KEEP_LEFT_TILES }
      : { x: 0, y: 0 };
    const share = 1 - (1 - SIDE_STEP_SHARE) ** this.steps;
    track.side = {
      x: track.side.x + (goal.x - track.side.x) * share,
      y: track.side.y + (goal.y - track.side.y) * share,
    };
    track.from = track.to;
    track.to = { x: at.x + track.side.x, y: at.y + track.side.y };
    track.covered_from = track.covered_to;
    track.covered_to += Math.hypot(track.to.x - track.from.x, track.to.y - track.from.y);
  }

  /** Ends a round of updates and forgets everyone who has left. */
  end_update(): void {
    for (const [id, track] of this.tracks) if (track.seen !== this.round) this.tracks.delete(id);
  }

  /**
   * Finds where to draw someone.
   *
   * @param id - The person.
   * @param fraction - How far the display is between the last two updates, from 0 to 1.
   * @returns The position and the ground walked, or undefined for a stranger.
   */
  sample(id: string, fraction: number): MotionSample | undefined {
    const track = this.tracks.get(id);
    if (!track) return undefined;
    const t = Math.max(0, Math.min(1, fraction));
    const covered = track.covered_from + (track.covered_to - track.covered_from) * t;
    return {
      x: track.from.x + (track.to.x - track.from.x) * t,
      y: track.from.y + (track.to.y - track.from.y) * t,
      covered,
    };
  }
}
