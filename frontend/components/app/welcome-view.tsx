import { Button } from '@/components/ui/button';
import styles from './welcome-view.module.css';

function WelcomeImage() {
  return (
    <svg
      width="64"
      height="64"
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="text-fg0 mb-4 size-16"
    >
      <path
        d="M15 24V40C15 40.7957 14.6839 41.5587 14.1213 42.1213C13.5587 42.6839 12.7956 43 12 43C11.2044 43 10.4413 42.6839 9.87868 42.1213C9.31607 41.5587 9 40.7957 9 40V24C9 23.2044 9.31607 22.4413 9.87868 21.8787C10.4413 21.3161 11.2044 21 12 21C12.7956 21 13.5587 21.3161 14.1213 21.8787C14.6839 22.4413 15 23.2044 15 24ZM22 5C21.2044 5 20.4413 5.31607 19.8787 5.87868C19.3161 6.44129 19 7.20435 19 8V56C19 56.7957 19.3161 57.5587 19.8787 58.1213C20.4413 58.6839 21.2044 59 22 59C22.7956 59 23.5587 58.6839 24.1213 58.1213C24.6839 57.5587 25 56.7957 25 56V8C25 7.20435 24.6839 6.44129 24.1213 5.87868C23.5587 5.31607 22.7956 5 22 5ZM32 13C31.2044 13 30.4413 13.3161 29.8787 13.8787C29.3161 14.4413 29 15.2044 29 16V48C29 48.7957 29.3161 49.5587 29.8787 50.1213C30.4413 50.6839 31.2044 51 32 51C32.7956 51 33.5587 50.6839 34.1213 50.1213C34.6839 49.5587 35 48.7957 35 48V16C35 15.2044 34.6839 14.4413 34.1213 13.8787C33.5587 13.3161 32.7956 13 32 13ZM42 21C41.2043 21 40.4413 21.3161 39.8787 21.8787C39.3161 22.4413 39 23.2044 39 24V40C39 40.7957 39.3161 41.5587 39.8787 42.1213C40.4413 42.6839 41.2043 43 42 43C42.7957 43 43.5587 42.6839 44.1213 42.1213C44.6839 41.5587 45 40.7957 45 40V24C45 23.2044 44.6839 22.4413 44.1213 21.8787C43.5587 21.3161 42.7957 21 42 21ZM52 17C51.2043 17 50.4413 17.3161 49.8787 17.8787C49.3161 18.4413 49 19.2044 49 20V44C49 44.7957 49.3161 45.5587 49.8787 46.1213C50.4413 46.6839 51.2043 47 52 47C52.7957 47 53.5587 46.6839 54.1213 46.1213C54.6839 45.5587 55 44.7957 55 44V20C55 19.2044 54.6839 18.4413 54.1213 17.8787C53.5587 17.3161 52.7957 17 52 17Z"
        fill="currentColor"
      />
    </svg>
  );
}

interface WelcomeViewProps {
  startButtonText: string;
  onStartCall: () => void;
}

export const WelcomeView = ({
  startButtonText,
  onStartCall,
  ref,
}: React.ComponentProps<'div'> & WelcomeViewProps) => {

  return (
    <div ref={ref} className={styles.content}>
      <nav className={styles.nav}>
        <div className={styles.brand}>
          <span className={styles.brandDot}></span>Sadie
        </div>
        <div className={styles.links}>
          <span>About</span>
          <span>How it works</span>
          <span>Practice</span>
        </div>
        <div className={styles.right}>
          <span>EN / HI</span>
          <span className={styles.toggle}>
            <i></i> AI Tutor
          </span>
        </div>
      </nav>

      <main className={styles.main}>
        <h1 className={styles.h1}>
          Real fluency begins with <em>real conversations.</em>
        </h1>
        <p className={styles.sub}>
          Skip the memorization. Talk naturally with Sadie, explore everyday topics, and build confidence one conversation at a time.
        </p>
        <div className={styles.hello}>Hello, Ayush.</div>
        <div className={styles.ready}>Ready to talk? Pick a topic and let the conversation flow.</div>

        <div className={styles.conversationContext}>
          <div className={styles.contextTitle}>What should we talk about?</div>
          <div className={styles.contextText}>
            “Apne day ke baare mein batao, college kaisa raha, kya seekha,
            ya simply apne plans share karo. Hinglish aur Hindi mix karna bilkul okay hai.”
          </div>
          <div className={styles.conversationExamples}>
            <span>“My day was surprisingly productive.”</span>
            <span>“I have been working on a new project.”</span>
            <span>“I want to improve my communication skills.”</span>
          </div>
        </div>

        {/* LiveKit Mic and Start Button replacing the custom mic wrap */}
        <div className="flex flex-col items-center justify-center mt-6">
          <WelcomeImage />
          <p className="text-white max-w-prose pt-1 leading-6 font-medium text-sm">
            Chat live with your voice AI agent
          </p>
          <Button
            size="lg"
            onClick={onStartCall}
            className="mt-6 w-64 rounded-full font-mono text-xs font-bold tracking-wider uppercase bg-white/10 hover:bg-white/20 text-white border border-white/20 shadow-[0_0_20px_rgba(80,200,255,0.12)]"
          >
            {startButtonText}
          </Button>
        </div>


        <div className={styles.chips}>
          <span className={styles.chip}>English</span>
          <span className={styles.chip}>English</span>
          <span className={styles.chip}>Hindi</span>
        </div>

        <div className={styles.glass}>
          <div className={styles.label}>SADIE</div>
          <div className={styles.quote}>
            “Hey Ayush! Aaj kuch interesting baat karte hain. Tum ready ho?”
          </div>
        </div>
        <div className={styles.mode}>Practice Mode · Beginner</div>
      </main>

      <div className={styles.status}>AI CONVERSATION CORE · LIVE</div>
    </div>
  );
};
