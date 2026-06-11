import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import HarnessDashboard from "@/components/HarnessDashboard";

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HarnessDashboard />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;
