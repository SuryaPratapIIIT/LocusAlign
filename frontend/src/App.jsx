import React, { useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import { MapPin, Search, CheckCircle, AlertTriangle, XCircle, Loader2 } from 'lucide-react';

// Custom icons for Map
const createColoredIcon = (color) => {
  return new L.DivIcon({
    className: 'bg-transparent',
    html: `<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" fill="${color}" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>`,
    iconSize: [32, 32],
    iconAnchor: [16, 32],
    popupAnchor: [0, -32],
  });
};

const defaultIcon = createColoredIcon('#3b82f6'); // Blue
const greenIcon = createColoredIcon('#22c55e');   // Green
const yellowIcon = createColoredIcon('#eab308');  // Yellow

// Component to handle map clicks and updating coordinates
function MapClickHandler({ setLat, setLng, setClickedPos }) {
  useMapEvents({
    click(e) {
      const lat = e.latlng.lat;
      const lng = e.latlng.lng;
      setLat(lat.toFixed(6));
      setLng(lng.toFixed(6));
      setClickedPos({ lat, lng });
    },
  });
  return null;
}

export default function App() {
  const [name, setName] = useState('');
  const [address, setAddress] = useState('');
  const [lat, setLat] = useState('40.712800');
  const [lng, setLng] = useState('-74.006000');
  const [clickedPos, setClickedPos] = useState(null);
  
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name || !lat || !lng) return;

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const res = await fetch('https://locusalign.onrender.com/v1/resolve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          name, 
          latitude: parseFloat(lat), 
          longitude: parseFloat(lng), 
          address 
        }),
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `HTTP Error ${res.status}`);
      }

      const data = await res.json();
      setResult(data.match || { resolution: 'no_match' });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const hasMatch = result && result.resolution !== 'no_match';

  return (
    <div className="flex h-screen w-full bg-slate-950 font-sans text-slate-200">
      
      {/* Side Panel */}
      <div className="w-full max-w-md bg-slate-900 border-r border-slate-800 flex flex-col shadow-2xl z-10 relative overflow-y-auto">
        <div className="p-6 border-b border-slate-800 bg-slate-900/50">
          <div className="flex items-center gap-3 text-emerald-400 font-bold text-xl mb-1 tracking-tight">
            <div className="p-2 bg-emerald-500/10 rounded-lg">
              <MapPin className="w-6 h-6" />
            </div>
            LocusAlign
          </div>
          <p className="text-slate-400 text-sm">Spatial Entity Resolution AI</p>
        </div>

        <div className="p-6 flex-1 flex flex-col gap-6">
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            
            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Business Name <span className="text-emerald-500">*</span></label>
              <input 
                type="text" 
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Joe's Pizza"
                required
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition-all placeholder:text-slate-600"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Address <span className="text-slate-600 lowercase">(optional)</span></label>
              <input 
                type="text" 
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                placeholder="7 Carmine St, New York"
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition-all placeholder:text-slate-600"
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider flex justify-between">
                  Latitude
                  <span className="text-[10px] text-slate-500 capitalize font-normal">Click map</span>
                </label>
                <input 
                  type="number" 
                  step="any"
                  value={lat}
                  onChange={(e) => setLat(e.target.value)}
                  required
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition-all placeholder:text-slate-600 font-mono"
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider flex justify-between">
                  Longitude
                  <span className="text-[10px] text-slate-500 capitalize font-normal">Click map</span>
                </label>
                <input 
                  type="number" 
                  step="any"
                  value={lng}
                  onChange={(e) => setLng(e.target.value)}
                  required
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition-all placeholder:text-slate-600 font-mono"
                />
              </div>
            </div>

            <button 
              type="submit" 
              disabled={loading}
              className="mt-4 w-full bg-emerald-600 hover:bg-emerald-500 text-white font-medium py-3 rounded-lg flex items-center justify-center gap-2 transition-all disabled:opacity-70 disabled:cursor-not-allowed shadow-[0_0_20px_rgba(5,150,105,0.2)]"
            >
              {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Search className="w-5 h-5" />}
              {loading ? 'Resolving Entity...' : 'Verify Operational Status'}
            </button>
          </form>

          {/* Results Area */}
          <div className="mt-4">
            {error && (
              <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm flex items-start gap-3">
                <XCircle className="w-5 h-5 shrink-0 mt-0.5" />
                <p>{error}</p>
              </div>
            )}

            {!error && result && (
              <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
                {result.resolution === 'auto_resolved' && (
                  <div className="p-5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex flex-col gap-3 shadow-lg">
                    <div className="flex items-center gap-2 text-emerald-400 font-semibold">
                      <CheckCircle className="w-5 h-5" />
                      Entity Verified!
                    </div>
                    <div className="space-y-1">
                      <p className="text-white font-medium">{result.name}</p>
                      {result.address && <p className="text-sm text-slate-400">{result.address}</p>}
                      <p className="text-xs text-slate-500 font-mono mt-2">Score: {(result.similarity_score * 100).toFixed(1)}%</p>
                    </div>
                  </div>
                )}

                {result.resolution === 'ambiguous_resolved' && (
                  <div className="p-5 rounded-xl bg-yellow-500/10 border border-yellow-500/30 flex flex-col gap-3 shadow-lg">
                    <div className="flex items-center gap-2 text-yellow-400 font-semibold">
                      <AlertTriangle className="w-5 h-5" />
                      Match resolved via AI reasoning.
                    </div>
                    <div className="space-y-1">
                      <p className="text-white font-medium">{result.name}</p>
                      {result.address && <p className="text-sm text-slate-400">{result.address}</p>}
                    </div>
                    <div className="mt-2 pt-3 border-t border-yellow-500/20 text-sm text-yellow-200/80 italic leading-relaxed">
                      "{result.arbiter_reasoning}"
                    </div>
                  </div>
                )}

                {result.resolution === 'no_match' && (
                  <div className="p-5 rounded-xl bg-slate-800 border border-slate-700 flex flex-col gap-3">
                    <div className="flex items-center gap-2 text-slate-400 font-semibold">
                      <XCircle className="w-5 h-5" />
                      No Match Found
                    </div>
                    <p className="text-sm text-slate-500">
                      No entity matched the provided name and location within acceptable bounds.
                    </p>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Map Area */}
      <div className="flex-1 relative z-0">
        <MapContainer 
          center={[40.7128, -74.0060]} 
          zoom={13} 
          zoomControl={false}
          className="w-full h-full"
        >
          {/* Using CartoDB Dark Matter tiles for a sleek dark mode look */}
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
            url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          />
          <MapClickHandler setLat={setLat} setLng={setLng} setClickedPos={setClickedPos} />
          
          {/* Show a pin where the user clicked, if they haven't submitted yet or if there's no match */}
          {clickedPos && !hasMatch && (
            <Marker position={[clickedPos.lat, clickedPos.lng]} icon={defaultIcon}>
              <Popup className="text-slate-900 font-semibold">Target Location</Popup>
            </Marker>
          )}

          {/* Show resolved pin */}
          {hasMatch && (
            <Marker 
              position={[result.latitude, result.longitude]} 
              icon={result.resolution === 'auto_resolved' ? greenIcon : yellowIcon}
            >
              <Popup>
                <div className="font-semibold text-slate-900">{result.name}</div>
                <div className="text-xs text-slate-500 mt-1">{result.address}</div>
              </Popup>
            </Marker>
          )}
        </MapContainer>
      </div>
      
    </div>
  );
}
