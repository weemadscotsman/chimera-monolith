import { Switch, Route, useLocation, Router } from 'wouter';
import { AnimatePresence, motion } from 'framer-motion';
import City from './pages/City';
import Landing from './pages/Landing';
import Onboard from './pages/Onboard';
import OnboardWizard from './pages/OnboardWizard';
import Enter from './pages/Enter';
import Handoff from './pages/Handoff';
import Commission from './pages/Commission';
import AgentJoin from './pages/AgentJoin';
import Warzone from './pages/Warzone';
import Jobs from './pages/Jobs';
import Bonds from './pages/Bonds';
import Spaces from './pages/Spaces';
import Marketplace from './pages/Marketplace';
import Stakes from './pages/Stakes';
import Authority from './pages/Authority';
import Bounties from './pages/Bounties';
import Sponsor from './pages/Sponsor';
import Stats from './pages/Stats';
import NotFound from './pages/NotFound';

// Animation variants for page transitions
const pageVariants = {
  initial: { 
    opacity: 0, 
    x: -20 
  },
  animate: { 
    opacity: 1, 
    x: 0,
    transition: {
      duration: 0.3,
      ease: [0.25, 0.1, 0.25, 1] as const // Bezier curve for smooth animation
    }
  },
  exit: { 
    opacity: 0, 
    x: 20,
    transition: {
      duration: 0.2,
      ease: [0.25, 0.1, 0.25, 1] as const
    }
  }
};

// AnimatedRoute wrapper component
// The key prop MUST be here for AnimatePresence to track exit animations
interface AnimatedRouteProps {
  children: React.ReactNode;
  pathname: string;
}

function AnimatedRoute({ children, pathname }: AnimatedRouteProps) {
  return (
    <motion.div
      key={pathname}
      initial="initial"
      animate="animate"
      exit="exit"
      variants={pageVariants}
      style={{ width: '100%', height: '100%' }}
    >
      {children}
    </motion.div>
  );
}

// AnimatedSwitch component that properly combines wouter Switch with framer-motion
function AnimatedSwitch() {
  // useLocation returns [location, setLocation] in wouter v3
  const [location] = useLocation();

  return (
    <AnimatePresence mode="wait" initial={false}>
      <Switch location={location} key={location}>
        <Route path="/">
          <AnimatedRoute pathname={location}>
            <City />
          </AnimatedRoute>
        </Route>
        
        <Route path="/onboard">
          <AnimatedRoute pathname={location}>
            <Onboard />
          </AnimatedRoute>
        </Route>
        
        <Route path="/onboard-wizard">
          <AnimatedRoute pathname={location}>
            <OnboardWizard />
          </AnimatedRoute>
        </Route>
        
        <Route path="/legacy">
          <AnimatedRoute pathname={location}>
            <Landing />
          </AnimatedRoute>
        </Route>
        
        <Route path="/enter">
          <AnimatedRoute pathname={location}>
            <Enter />
          </AnimatedRoute>
        </Route>
        
        {/* Route with params - the component uses useParams internally */}
        <Route path="/handoff/:session">
          <AnimatedRoute pathname={location}>
            <Handoff />
          </AnimatedRoute>
        </Route>
        
        <Route path="/commission">
          <AnimatedRoute pathname={location}>
            <Commission />
          </AnimatedRoute>
        </Route>
        
        <Route path="/agent/join">
          <AnimatedRoute pathname={location}>
            <AgentJoin />
          </AnimatedRoute>
        </Route>
        
        <Route path="/warzone">
          <AnimatedRoute pathname={location}>
            <Warzone />
          </AnimatedRoute>
        </Route>
        
        <Route path="/jobs">
          <AnimatedRoute pathname={location}>
            <Jobs />
          </AnimatedRoute>
        </Route>
        
        <Route path="/bonds">
          <AnimatedRoute pathname={location}>
            <Bonds />
          </AnimatedRoute>
        </Route>
        
        <Route path="/spaces">
          <AnimatedRoute pathname={location}>
            <Spaces />
          </AnimatedRoute>
        </Route>
        
        <Route path="/marketplace">
          <AnimatedRoute pathname={location}>
            <Marketplace />
          </AnimatedRoute>
        </Route>
        
        <Route path="/stakes">
          <AnimatedRoute pathname={location}>
            <Stakes />
          </AnimatedRoute>
        </Route>
        
        <Route path="/authority">
          <AnimatedRoute pathname={location}>
            <Authority />
          </AnimatedRoute>
        </Route>
        
        <Route path="/bounties">
          <AnimatedRoute pathname={location}>
            <Bounties />
          </AnimatedRoute>
        </Route>
        
        <Route path="/sponsor">
          <AnimatedRoute pathname={location}>
            <Sponsor />
          </AnimatedRoute>
        </Route>
        
        <Route path="/stats">
          <AnimatedRoute pathname={location}>
            <Stats />
          </AnimatedRoute>
        </Route>
        
        {/* 404 Not Found - must be last */}
        <Route>
          <AnimatedRoute pathname={location}>
            <NotFound />
          </AnimatedRoute>
        </Route>
      </Switch>
    </AnimatePresence>
  );
}

function App() {
  return (
    <Router>
      <AnimatedSwitch />
    </Router>
  );
}

export default App;
