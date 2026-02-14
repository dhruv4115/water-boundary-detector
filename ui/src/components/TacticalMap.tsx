import { useEffect, useRef, useMemo } from "react";
import { MapContainer, TileLayer, GeoJSON, useMap, Popup, CircleMarker } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

interface TacticalMapProps {
  geojson: any;
}

// Fix for default marker icons in Leaflet with React
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

// Component to handle map bounds updates
function MapBoundsUpdater({ geojson }: { geojson: any }) {
  const map = useMap();

  useEffect(() => {
    if (!geojson || !geojson.features || geojson.features.length === 0) {
      return;
    }

    try {
      // Create a GeoJSON layer to calculate bounds
      const geoJsonLayer = L.geoJSON(geojson);
      const bounds = geoJsonLayer.getBounds();

      // Check if bounds are valid
      if (bounds.isValid()) {
        // Fit map to bounds with padding
        map.fitBounds(bounds, {
          padding: [50, 50],
          maxZoom: 18,
        });
      }
    } catch (error) {
      console.error("Error updating map bounds:", error);
    }
  }, [geojson, map]);

  return null;
}


export const TacticalMap = ({ geojson }: TacticalMapProps) => {
  const mapRef = useRef<L.Map | null>(null);

  // Calculate initial center from GeoJSON if available
  const getInitialCenter = (): [number, number] => {
    if (!geojson || !geojson.features || geojson.features.length === 0) {
      return [20, 0]; // Default center
    }

    try {
      // Extract all coordinates from GeoJSON
      const allCoords: number[][] = [];
      geojson.features.forEach((feature: any) => {
        if (feature.geometry && feature.geometry.coordinates) {
          const coords = feature.geometry.coordinates;
          if (feature.geometry.type === "Polygon") {
            coords[0].forEach((coord: number[]) => {
              allCoords.push(coord);
            });
          }
        }
      });

      if (allCoords.length > 0) {
        // Calculate center
        const lats = allCoords.map((c) => c[1]);
        const lons = allCoords.map((c) => c[0]);
        const centerLat = (Math.max(...lats) + Math.min(...lats)) / 2;
        const centerLon = (Math.max(...lons) + Math.min(...lons)) / 2;
        return [centerLat, centerLon];
      }
    } catch (error) {
      console.error("Error calculating initial center:", error);
    }

    return [20, 0]; // Default fallback
  };

  // Calculate polygon centers for markers
  const polygonCenters = useMemo(() => {
    if (!geojson || !geojson.features) return [];
    
    return geojson.features.map((feature: any, index: number) => {
      if (feature.geometry?.type === "Polygon" && feature.geometry.coordinates?.[0]) {
        const coords = feature.geometry.coordinates[0];
        // Calculate centroid
        let sumLat = 0, sumLon = 0;
        coords.forEach((coord: number[]) => {
          sumLon += coord[0];
          sumLat += coord[1];
        });
        return {
          lat: sumLat / coords.length,
          lon: sumLon / coords.length,
          id: feature.properties?.id ?? index,
          area: feature.properties?.area ?? 0,
        };
      }
      return null;
    }).filter(Boolean);
  }, [geojson]);

  if (!geojson || !geojson.features || geojson.features.length === 0) {
    return (
      <div className="tactical-panel p-8 corner-brackets text-center">
        <p className="text-muted-foreground">No georeferenced data available</p>
        <p className="text-xs text-muted-foreground mt-2">
          Make sure to provide georeferencing parameters before processing
        </p>
      </div>
    );
  }

  // Custom style function for GeoJSON
  const geoJsonStyle = (feature: any) => {
    return {
      color: '#00d9ff', // Tactical cyan
      weight: 3,
      opacity: 0.9,
      fillColor: '#00d9ff',
      fillOpacity: 0.3,
    };
  };

  const onEachFeature = (feature: any, layer: L.Layer) => {
    const props = feature.properties || {};
    const area = props.area ? `${Math.round(props.area)} px²` : 'N/A';
    const popupContent = `
      <div style="font-family: monospace; font-size: 12px; color: #00d9ff;">
        <strong style="color: #00d9ff; font-size: 14px;">🌊 Water Boundary #${props.id !== undefined ? props.id + 1 : 'N/A'}</strong><br/>
        <div style="margin-top: 8px;">
          <div><strong>Area:</strong> ${area}</div>
          <div><strong>Points:</strong> ${feature.geometry.coordinates[0]?.length || 0}</div>
        </div>
      </div>
    `;
    layer.bindPopup(popupContent);
    
    // Add hover effects
    layer.on({
      mouseover: (e) => {
        const layer = e.target;
        layer.setStyle({
          weight: 5,
          fillOpacity: 0.5,
          color: '#00ffff',
        });
      },
      mouseout: (e) => {
        const layer = e.target;
        layer.setStyle({
          weight: 3,
          fillOpacity: 0.3,
          color: '#00d9ff',
        });
      },
    });
  };

  return (
    <div className="tactical-panel p-1 corner-brackets hover:shadow-elevated transition-all duration-500">
      <MapContainer
        center={getInitialCenter()}
        zoom={13}
        style={{ height: "500px", width: "100%", zIndex: 0 }}
        className="rounded-lg"
        ref={mapRef}
        scrollWheelZoom={true}
      >
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        />
        <GeoJSON 
          data={geojson} 
          style={geoJsonStyle}
          onEachFeature={onEachFeature}
        />
        {/* Add markers at polygon centers */}
        {polygonCenters.map((center: any, index: number) => (
          <CircleMarker
            key={index}
            center={[center.lat, center.lon]}
            radius={6}
            pathOptions={{
              color: '#00d9ff',
              fillColor: '#00d9ff',
              fillOpacity: 0.8,
              weight: 2,
            }}
          >
            <Popup>
              <div style="font-family: monospace; font-size: 12px;">
                <strong>Water Boundary Center</strong><br/>
                ID: {center.id + 1}<br/>
                Area: {Math.round(center.area)} px²
              </div>
            </Popup>
          </CircleMarker>
        ))}
        <MapBoundsUpdater geojson={geojson} />
      </MapContainer>
    </div>
  );
};
