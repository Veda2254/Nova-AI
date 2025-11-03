// frontend/src/Cubes.js
import { useCallback, useEffect, useRef } from 'react';
import gsap from 'gsap';
import './Cubes.css';

const Cubes = ({
  // --- MODIFIED: Changed gridSize to gridCols and gridRows ---
  gridCols = 14,
  gridRows = 9,
  cubeSize,
  maxAngle = 45,
  radius = 3,
  easing = 'power3.out',
  duration = { enter: 0.3, leave: 0.6 },
  cellGap,
  borderStyle = '2px dashed #8A2BE2',
  faceColor = 'transparent',
  shadow = false,
  autoAnimate = true,
  rippleOnClick = true,
  rippleColor = '#8A2BE2',
  rippleSpeed = 2,
  showNova = true // New prop to control NOVA display
}) => {
  const sceneRef = useRef(null);
  const rafRef = useRef(null);
  const idleTimerRef = useRef(null);
  const userActiveRef = useRef(false);
  const simPosRef = useRef({ x: 0, y: 0 });
  const simTargetRef = useRef({ x: 0, y: 0 });
  const simRAFRef = useRef(null);

  // NOVA pattern - defining which cubes should be colored for each letter
  // Grid is 9 rows x 14 cols, letters will be positioned to spell "NOVA"
  const novaPattern = [
    // N - columns 0-2
    [2, 0], [3, 0], [4, 0], [5, 0], // Left vertical line
    [2, 3], [3, 3], [4, 3], [5, 3],
    [3, 1], [4, 2], // Diagonal
    
    // O - columns 4-6
    [2, 5], [2, 6], [2, 7], // Top
    [3, 5], [3, 7],         // Sides
    [4, 5], [4, 7],         // Sides
    [5, 5], [5, 6], [5, 7], // Bottom
    
    // V - columns 8-10
    [2, 9], [2, 11],        // Top corners
    [3, 9], [3, 11],        // 
    [4, 9], [4, 11],        // 
    [5, 10],                 // Bottom center
    
    // A - columns 12-13
    [2, 14],      // Top
    [3, 13], [3, 15],       // Upper sides
    [4, 13], [4 ,14], [4, 15],       // Middle sides + horizontal bar
    [5, 15], [5, 13],       // Lower sides      
  ];

  // Function to check if a cube should display NOVA
  const isNovaCube = (row, col) => {
    return showNova && novaPattern.some(([r, c]) => r === row && c === col);
  };

  const colGap = typeof cellGap === 'number' ? `${cellGap}px` : cellGap?.col !== undefined ? `${cellGap.col}px` : '2px';
  const rowGap = typeof cellGap === 'number' ? `${cellGap}px` : cellGap?.row !== undefined ? `${cellGap.row}px` : '2px';

  const enterDur = duration.enter;
  const leaveDur = duration.leave;

  const tiltAt = useCallback(
    (rowCenter, colCenter) => {
      if (!sceneRef.current) return;
      sceneRef.current.querySelectorAll('.cube').forEach(cube => {
        const r = +cube.dataset.row;
        const c = +cube.dataset.col;
        const dist = Math.hypot(r - rowCenter, c - colCenter);
        if (dist <= radius) {
          const pct = 1 - dist / radius;
          const angle = pct * maxAngle;
          gsap.to(cube, {
            duration: enterDur,
            ease: easing,
            overwrite: true,
            rotateX: -angle,
            rotateY: angle
          });
        } else {
          gsap.to(cube, {
            duration: leaveDur,
            ease: 'power3.out',
            overwrite: true,
            rotateX: 0,
            rotateY: 0
          });
        }
      });
    },
    [radius, maxAngle, enterDur, leaveDur, easing]
  );

  const onPointerMove = useCallback(
    e => {
      userActiveRef.current = true;
      if (idleTimerRef.current) clearTimeout(idleTimerRef.current);

      const rect = sceneRef.current.getBoundingClientRect();
      // --- MODIFIED: Use gridCols and gridRows for calculation ---
      const cellW = rect.width / gridCols;
      const cellH = rect.height / gridRows;
      const colCenter = (e.clientX - rect.left) / cellW;
      const rowCenter = (e.clientY - rect.top) / cellH;

      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      rafRef.current = requestAnimationFrame(() => tiltAt(rowCenter, colCenter));

      idleTimerRef.current = setTimeout(() => {
        userActiveRef.current = false;
      }, 3000);
    },
    // --- MODIFIED: Update dependencies ---
    [gridCols, gridRows, tiltAt]
  );

  const resetAll = useCallback(() => {
    if (!sceneRef.current) return;
    sceneRef.current.querySelectorAll('.cube').forEach(cube =>
      gsap.to(cube, {
        duration: leaveDur,
        rotateX: 0,
        rotateY: 0,
        ease: 'power3.out'
      })
    );
  }, [leaveDur]);

  const onTouchMove = useCallback(
    e => {
      e.preventDefault();
      userActiveRef.current = true;
      if (idleTimerRef.current) clearTimeout(idleTimerRef.current);

      const rect = sceneRef.current.getBoundingClientRect();
      // --- MODIFIED: Use gridCols and gridRows for calculation ---
      const cellW = rect.width / gridCols;
      const cellH = rect.height / gridRows;

      const touch = e.touches[0];
      const colCenter = (touch.clientX - rect.left) / cellW;
      const rowCenter = (touch.clientY - rect.top) / cellH;

      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      rafRef.current = requestAnimationFrame(() => tiltAt(rowCenter, colCenter));

      idleTimerRef.current = setTimeout(() => {
        userActiveRef.current = false;
      }, 3000);
    },
    // --- MODIFIED: Update dependencies ---
    [gridCols, gridRows, tiltAt]
  );

  const onTouchStart = useCallback(() => {
    userActiveRef.current = true;
  }, []);

  const onTouchEnd = useCallback(() => {
    if (!sceneRef.current) return;
    resetAll();
  }, [resetAll]);

  const onClick = useCallback(
    e => {
      if (!rippleOnClick || !sceneRef.current) return;
      const rect = sceneRef.current.getBoundingClientRect();
      // --- MODIFIED: Use gridCols and gridRows for calculation ---
      const cellW = rect.width / gridCols;
      const cellH = rect.height / gridRows;

      const clientX = e.clientX || (e.touches && e.touches[0].clientX);
      const clientY = e.clientY || (e.touches && e.touches[0].clientY);

      const colHit = Math.floor((clientX - rect.left) / cellW);
      const rowHit = Math.floor((clientY - rect.top) / cellH);

      const baseRingDelay = 0.15;
      const baseAnimDur = 0.3;
      const baseHold = 0.6;

      const spreadDelay = baseRingDelay / rippleSpeed;
      const animDuration = baseAnimDur / rippleSpeed;
      const holdTime = baseHold / rippleSpeed;

      const rings = {};
      sceneRef.current.querySelectorAll('.cube').forEach(cube => {
        const r = +cube.dataset.row;
        const c = +cube.dataset.col;
        const dist = Math.hypot(r - rowHit, c - colHit);
        const ring = Math.round(dist);
        if (!rings[ring]) rings[ring] = [];
        rings[ring].push(cube);
      });

      Object.keys(rings)
        .map(Number)
        .sort((a, b) => a - b)
        .forEach(ring => {
          const delay = ring * spreadDelay;
          const faces = rings[ring].flatMap(cube => Array.from(cube.querySelectorAll('.cube-face')));

          gsap.to(faces, {
            backgroundColor: rippleColor,
            duration: animDuration,
            delay,
            ease: 'power3.out'
          });
          gsap.to(faces, {
            backgroundColor: faceColor,
            duration: animDuration,
            delay: delay + animDuration + holdTime,
            ease: 'power3.out'
          });
        });
    },
    // --- MODIFIED: Update dependencies ---
    [rippleOnClick, gridCols, gridRows, faceColor, rippleColor, rippleSpeed]
  );

  useEffect(() => {
    if (!autoAnimate || !sceneRef.current) return;
    simPosRef.current = {
      x: Math.random() * gridCols,
      y: Math.random() * gridRows
    };
    simTargetRef.current = {
      x: Math.random() * gridCols,
      y: Math.random() * gridRows
    };
    const speed = 0.02;
    const loop = () => {
      if (!userActiveRef.current) {
        const pos = simPosRef.current;
        const tgt = simTargetRef.current;
        pos.x += (tgt.x - pos.x) * speed;
        pos.y += (tgt.y - pos.y) * speed;
        tiltAt(pos.y, pos.x);
        if (Math.hypot(pos.x - tgt.x, pos.y - tgt.y) < 0.1) {
          simTargetRef.current = {
            x: Math.random() * gridCols,
            y: Math.random() * gridRows
          };
        }
      }
      simRAFRef.current = requestAnimationFrame(loop);
    };
    simRAFRef.current = requestAnimationFrame(loop);
    return () => {
      if (simRAFRef.current != null) {
        cancelAnimationFrame(simRAFRef.current);
      }
    };
  }, 
  // --- MODIFIED: Update dependencies ---
  [autoAnimate, gridCols, gridRows, tiltAt]);

  useEffect(() => {
    const el = sceneRef.current;
    if (!el) return;

    el.addEventListener('pointermove', onPointerMove);
    el.addEventListener('pointerleave', resetAll);
    el.addEventListener('click', onClick);

    el.addEventListener('touchmove', onTouchMove, { passive: false });
    el.addEventListener('touchstart', onTouchStart, { passive: true });
    el.addEventListener('touchend', onTouchEnd, { passive: true });

    return () => {
      el.removeEventListener('pointermove', onPointerMove);
      el.removeEventListener('pointerleave', resetAll);
      el.removeEventListener('click', onClick);

      el.removeEventListener('touchmove', onTouchMove);
      el.removeEventListener('touchstart', onTouchStart);
      el.removeEventListener('touchend', onTouchEnd);

      rafRef.current != null && cancelAnimationFrame(rafRef.current);
      idleTimerRef.current && clearTimeout(idleTimerRef.current);
    };
  }, [onPointerMove, resetAll, onClick, onTouchMove, onTouchStart, onTouchEnd]);

  // --- MODIFIED: Create separate arrays for rows and columns ---
  const rows = Array.from({ length: gridRows });
  const cols = Array.from({ length: gridCols });
  
  const sceneStyle = {
    // --- MODIFIED: Use gridCols and gridRows for the grid template ---
    gridTemplateColumns: cubeSize ? `repeat(${gridCols}, ${cubeSize}px)` : `repeat(${gridCols}, 1fr)`,
    gridTemplateRows: cubeSize ? `repeat(${gridRows}, ${cubeSize}px)` : `repeat(${gridRows}, 1fr)`,
    columnGap: colGap,
    rowGap: rowGap
  };
  const wrapperStyle = {
    '--cube-face-border': borderStyle,
    '--cube-face-bg': faceColor,
    '--cube-face-shadow': shadow === true ? '0 0 6px rgba(0,0,0,.5)' : shadow || 'none',
    ...(cubeSize
      ? {
          // --- MODIFIED: Use gridCols and gridRows for width/height calculation ---
          width: `${gridCols * cubeSize}px`,
          height: `${gridRows * cubeSize}px`
        }
      : {})
  };

  return (
    <div className="cubes-animation-wrapper" style={wrapperStyle}>
      <div ref={sceneRef} className="cubes-scene" style={sceneStyle}>
        {/* --- MODIFIED: Use a nested loop over rows and cols with NOVA pattern --- */}
        {rows.map((_, r) =>
          cols.map((__, c) => (
            <div 
              key={`${r}-${c}`} 
              className={`cube ${isNovaCube(r, c) ? 'nova-cube' : ''}`}
              data-row={r} 
              data-col={c}
            >
              <div className="cube-face cube-face--top" />
              <div className="cube-face cube-face--bottom" />
              <div className="cube-face cube-face--left" />
              <div className="cube-face cube-face--right" />
              <div className="cube-face cube-face--front" />
              <div className="cube-face cube-face--back" />
            </div>
          ))
        )}
      </div>
    </div>
  );
};

export default Cubes;