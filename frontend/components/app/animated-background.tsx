'use client';

import { useEffect, useState } from 'react';
import styles from './animated-background.module.css';

interface ParticleStyle {
  id: number;
  left: string;
  animationDuration: string;
  animationDelay: string;
  transform: string;
}

export function AnimatedBackground() {
  const [particles, setParticles] = useState<ParticleStyle[]>([]);

  useEffect(() => {
    // Generate ambient particles on the client side only to avoid hydration mismatch
    const newParticles: ParticleStyle[] = [];
    for (let i = 0; i < 55; i++) {
      newParticles.push({
        id: i,
        left: `${Math.random() * 100}%`,
        animationDuration: `${8 + Math.random() * 16}s`,
        animationDelay: `${-Math.random() * 20}s`,
        transform: `scale(${0.5 + Math.random() * 1.5})`,
      });
    }
    setParticles(newParticles);
  }, []);

  return (
    <div className={styles.scene}>
      <div className={styles.cloud}></div>
      <div className={`${styles.cloud} ${styles.cloudTwo}`}></div>
      <div className={styles.beam}></div>
      
      <div className={styles.reactor}>
        <div className={styles.outerRing}></div>
        <div className={`${styles.outerRing} ${styles.outerRing2}`}></div>
        <div className={`${styles.energyRing} ${styles.energyRing1}`}></div>
        <div className={`${styles.energyRing} ${styles.energyRing2}`}></div>
        <div className={`${styles.energyRing} ${styles.energyRing3}`}></div>
        <div className={styles.triangle}></div>
        <div className={`${styles.triangle} ${styles.triangle2}`}></div>
        <div className={styles.core}></div>
        <div className={styles.coreGlow}></div>
        <div className={styles.reactorSpokes}></div>
      </div>
      
      <div className={styles.particles}>
        {particles.map((p) => (
          <span
            key={p.id}
            className={styles.p}
            style={{
              left: p.left,
              animationDuration: p.animationDuration,
              animationDelay: p.animationDelay,
              transform: p.transform,
            }}
          />
        ))}
      </div>
    </div>
  );
}
