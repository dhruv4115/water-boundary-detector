import { useState, useEffect } from "react";
import { Label } from "./ui/label";
import { Input } from "./ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "./ui/select";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";

interface GeoreferenceControlsProps {
  onParametersChange: (params: any) => void;
  autoDetectedSource?: string;
}

export const GeoreferenceControls = ({
  onParametersChange,
  autoDetectedSource,
}: GeoreferenceControlsProps) => {
  const [imageSource, setImageSource] = useState(autoDetectedSource || "satellite");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  
  // Common parameters
  const [height, setHeight] = useState("");
  
  // Satellite-specific
  const [gsd, setGsd] = useState("");
  const [heading, setHeading] = useState("");
  
  // Drone/Wall-mounted
  const [fov, setFov] = useState("");
  const [fovType, setFovType] = useState("horizontal");
  const [pitch, setPitch] = useState("");
  const [cameraHeading, setCameraHeading] = useState("");
  
  // Optional/Advanced
  const [roll, setRoll] = useState("");
  const [sensorWidth, setSensorWidth] = useState("");
  const [sensorHeight, setSensorHeight] = useState("");
  const [focalLength, setFocalLength] = useState("");

  // Validation errors
  const [errors, setErrors] = useState<Record<string, string>>({});

  // Validate and update parameters whenever any field changes
  useEffect(() => {
    const newErrors: Record<string, string> = {};

    // Validate common fields
    const latError = validateLatitude(latitude);
    if (latError) newErrors.latitude = latError;

    const lonError = validateLongitude(longitude);
    if (lonError) newErrors.longitude = lonError;

    // Validate based on source type
    if (imageSource === "satellite") {
      if (!gsd && !height) {
        newErrors.gsd = "Either GSD or height is required";
      } else {
        if (gsd) {
          const gsdError = validatePositiveNumber(gsd, "GSD");
          if (gsdError) newErrors.gsd = gsdError;
        }
        if (height) {
          const heightError = validatePositiveNumber(height, "Height");
          if (heightError) newErrors.height = heightError;
        }
      }
      const headingError = validateHeading(heading);
      if (headingError) newErrors.heading = headingError;
    } else if (imageSource === "drone" || imageSource === "wall_mounted") {
      const heightError = validatePositiveNumber(height, "Height");
      if (heightError) newErrors.height = heightError;

      const fovError = validateAngle(fov, 0, 180, "FOV");
      if (fovError) newErrors.fov = fovError;

      const pitchError = validateAngle(pitch, 0, 90, "Pitch");
      if (pitchError) newErrors.pitch = pitchError;

      const headingError = validateHeading(cameraHeading);
      if (headingError) newErrors.cameraHeading = headingError;

      // Optional fields
      if (roll) {
        const rollError = validateAngle(roll, -180, 180, "Roll");
        if (rollError) newErrors.roll = rollError;
      }
      if (sensorWidth) {
        const swError = validatePositiveNumber(sensorWidth, "Sensor Width");
        if (swError) newErrors.sensorWidth = swError;
      }
      if (sensorHeight) {
        const shError = validatePositiveNumber(sensorHeight, "Sensor Height");
        if (shError) newErrors.sensorHeight = shError;
      }
      if (focalLength) {
        const flError = validatePositiveNumber(focalLength, "Focal Length");
        if (flError) newErrors.focalLength = flError;
      }
    }

    setErrors(newErrors);

    // Build params object
    const params: any = {
      imageSource,
      latitude,
      longitude,
    };

    // Satellite-specific
    if (imageSource === "satellite") {
      if (gsd) params.gsd = gsd;
      if (heading) params.heading = heading;
      if (height) params.height = height; // Fallback if GSD not provided
    }

    // Drone/Wall-mounted
    if (imageSource === "drone" || imageSource === "wall_mounted") {
      if (height) params.height = height;
      if (fov) params.fov = fov;
      if (fovType) params.fovType = fovType;
      if (pitch) params.pitch = pitch;
      if (cameraHeading) params.heading = cameraHeading;
      if (roll) params.roll = roll;
      if (sensorWidth) params.sensorWidth = sensorWidth;
      if (sensorHeight) params.sensorHeight = sensorHeight;
      if (focalLength) params.focalLength = focalLength;
    }

    onParametersChange(params);
  }, [
    imageSource,
    latitude,
    longitude,
    height,
    gsd,
    heading,
    fov,
    fovType,
    pitch,
    cameraHeading,
    roll,
    sensorWidth,
    sensorHeight,
    focalLength,
    onParametersChange,
  ]);

  const handleSourceChange = (value: string) => {
    setImageSource(value);
  };

  // Validation functions
  const validateLatitude = (value: string): string | null => {
    if (!value) return "Latitude is required";
    const num = parseFloat(value);
    if (isNaN(num)) return "Must be a valid number";
    if (num < -90 || num > 90) return "Must be between -90 and 90";
    return null;
  };

  const validateLongitude = (value: string): string | null => {
    if (!value) return "Longitude is required";
    const num = parseFloat(value);
    if (isNaN(num)) return "Must be a valid number";
    if (num < -180 || num > 180) return "Must be between -180 and 180";
    return null;
  };

  const validatePositiveNumber = (value: string, fieldName: string): string | null => {
    if (!value) return null; // Optional fields
    const num = parseFloat(value);
    if (isNaN(num)) return `Must be a valid number`;
    if (num <= 0) return `Must be greater than 0`;
    return null;
  };

  const validateAngle = (value: string, min: number, max: number, fieldName: string): string | null => {
    if (!value) return null; // Optional fields
    const num = parseFloat(value);
    if (isNaN(num)) return `Must be a valid number`;
    if (num < min || num > max) return `Must be between ${min} and ${max} degrees`;
    return null;
  };

  const validateHeading = (value: string): string | null => {
    if (!value) return null;
    const num = parseFloat(value);
    if (isNaN(num)) return "Must be a valid number";
    if (num < 0 || num >= 360) return "Must be between 0 and 360 degrees";
    return null;
  };

  const handleInputChange = (setter: (value: string) => void) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setter(e.target.value);
  };

  const handleSelectChange = (setter: (value: string) => void) => (value: string) => {
    setter(value);
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Georeferencing Parameters</CardTitle>
          <CardDescription>
            Configure parameters based on your image source type
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Image Source Selection */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <Label>Image Source *</Label>
              {autoDetectedSource && autoDetectedSource === imageSource && (
                <span className="text-xs text-tactical-green hud-text">
                  ✓ Auto-detected
                </span>
              )}
            </div>
            <Select value={imageSource} onValueChange={handleSourceChange}>
              <SelectTrigger className={autoDetectedSource && autoDetectedSource === imageSource ? "border-tactical-green/50" : ""}>
                <SelectValue placeholder="Select image source" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="satellite">Satellite</SelectItem>
                <SelectItem value="drone">Drone</SelectItem>
                <SelectItem value="wall_mounted">Wall-Mounted Camera</SelectItem>
              </SelectContent>
            </Select>
            {autoDetectedSource && autoDetectedSource !== imageSource && (
              <p className="text-xs text-muted-foreground">
                Auto-detected: <span className="text-tactical-green font-mono">{autoDetectedSource}</span> (you can override)
              </p>
            )}
          </div>

          {/* Position (Common) */}
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="latitude">Latitude *</Label>
              <Input
                id="latitude"
                type="number"
                step="any"
                placeholder="e.g., 40.7128"
                value={latitude}
                onChange={handleInputChange(setLatitude)}
                className={errors.latitude ? "border-red-500" : ""}
              />
              {errors.latitude && (
                <p className="text-xs text-red-500">{errors.latitude}</p>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="longitude">Longitude *</Label>
              <Input
                id="longitude"
                type="number"
                step="any"
                placeholder="e.g., -74.0060"
                value={longitude}
                onChange={handleInputChange(setLongitude)}
                className={errors.longitude ? "border-red-500" : ""}
              />
              {errors.longitude && (
                <p className="text-xs text-red-500">{errors.longitude}</p>
              )}
            </div>
          </div>

          {/* Satellite-Specific Parameters */}
          {imageSource === "satellite" && (
            <>
              <div className="space-y-2">
                <Label htmlFor="gsd">Ground Sample Distance (GSD) - meters/pixel *</Label>
                <Input
                  id="gsd"
                  type="number"
                  step="any"
                  placeholder="e.g., 0.5"
                  value={gsd}
                  onChange={handleInputChange(setGsd)}
                  className={errors.gsd ? "border-red-500" : ""}
                />
                {errors.gsd ? (
                  <p className="text-xs text-red-500">{errors.gsd}</p>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    Or provide height below as fallback
                  </p>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="height">Height from Ground (meters)</Label>
                <Input
                  id="height"
                  type="number"
                  step="any"
                  placeholder="e.g., 500"
                  value={height}
                  onChange={handleInputChange(setHeight)}
                  className={errors.height ? "border-red-500" : ""}
                />
                {errors.height && (
                  <p className="text-xs text-red-500">{errors.height}</p>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="heading">Image Heading (degrees from north) *</Label>
                <Input
                  id="heading"
                  type="number"
                  step="any"
                  placeholder="e.g., 0 (north), 90 (east)"
                  value={heading}
                  onChange={handleInputChange(setHeading)}
                  className={errors.heading ? "border-red-500" : ""}
                />
                {errors.heading ? (
                  <p className="text-xs text-red-500">{errors.heading}</p>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    0° = North, 90° = East, 180° = South, 270° = West
                  </p>
                )}
              </div>
            </>
          )}

          {/* Drone/Wall-Mounted Parameters */}
          {(imageSource === "drone" || imageSource === "wall_mounted") && (
            <>
              <div className="space-y-2">
                <Label htmlFor="height">Height from Ground (meters) *</Label>
                <Input
                  id="height"
                  type="number"
                  step="any"
                  placeholder="e.g., 100"
                  value={height}
                  onChange={handleInputChange(setHeight)}
                  className={errors.height ? "border-red-500" : ""}
                />
                {errors.height && (
                  <p className="text-xs text-red-500">{errors.height}</p>
                )}
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="fov">Field of View (FOV) - degrees *</Label>
                  <Input
                    id="fov"
                    type="number"
                    step="any"
                    placeholder="e.g., 60"
                    value={fov}
                    onChange={handleInputChange(setFov)}
                    className={errors.fov ? "border-red-500" : ""}
                  />
                  {errors.fov && (
                    <p className="text-xs text-red-500">{errors.fov}</p>
                  )}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="fovType">FOV Type *</Label>
                  <Select value={fovType} onValueChange={handleSelectChange(setFovType)}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="horizontal">Horizontal</SelectItem>
                      <SelectItem value="vertical">Vertical</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="pitch">Camera Pitch (degrees) *</Label>
                <Input
                  id="pitch"
                  type="number"
                  step="any"
                  placeholder="e.g., 45 (0° = horizontal, 90° = straight down)"
                  value={pitch}
                  onChange={handleInputChange(setPitch)}
                  className={errors.pitch ? "border-red-500" : ""}
                />
                {errors.pitch ? (
                  <p className="text-xs text-red-500">{errors.pitch}</p>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    0° = horizontal, 90° = straight down
                  </p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="cameraHeading">Camera Heading/Azimuth (degrees) *</Label>
                <Input
                  id="cameraHeading"
                  type="number"
                  step="any"
                  placeholder="e.g., 0 (north), 90 (east)"
                  value={cameraHeading}
                  onChange={handleInputChange(setCameraHeading)}
                  className={errors.cameraHeading ? "border-red-500" : ""}
                />
                {errors.cameraHeading ? (
                  <p className="text-xs text-red-500">{errors.cameraHeading}</p>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    0° = North, 90° = East, 180° = South, 270° = West
                  </p>
                )}
              </div>

              {/* Advanced/Optional Parameters */}
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Advanced Parameters (Optional)</CardTitle>
                  <CardDescription className="text-xs">
                    For improved accuracy
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="roll">Camera Roll (degrees)</Label>
                    <Input
                      id="roll"
                      type="number"
                      step="any"
                      placeholder="e.g., 0"
                      value={roll}
                      onChange={handleInputChange(setRoll)}
                      className={errors.roll ? "border-red-500" : ""}
                    />
                    {errors.roll ? (
                      <p className="text-xs text-red-500">{errors.roll}</p>
                    ) : (
                      <p className="text-xs text-muted-foreground">
                        Tilt around optical axis (usually 0°)
                      </p>
                    )}
                  </div>

                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="sensorWidth">Sensor Width (mm)</Label>
                      <Input
                        id="sensorWidth"
                        type="number"
                        step="any"
                        placeholder="e.g., 23.5"
                        value={sensorWidth}
                        onChange={handleInputChange(setSensorWidth)}
                        className={errors.sensorWidth ? "border-red-500" : ""}
                      />
                      {errors.sensorWidth && (
                        <p className="text-xs text-red-500">{errors.sensorWidth}</p>
                      )}
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="sensorHeight">Sensor Height (mm)</Label>
                      <Input
                        id="sensorHeight"
                        type="number"
                        step="any"
                        placeholder="e.g., 15.6"
                        value={sensorHeight}
                        onChange={handleInputChange(setSensorHeight)}
                        className={errors.sensorHeight ? "border-red-500" : ""}
                      />
                      {errors.sensorHeight && (
                        <p className="text-xs text-red-500">{errors.sensorHeight}</p>
                      )}
                    </div>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="focalLength">Focal Length (mm)</Label>
                    <Input
                      id="focalLength"
                      type="number"
                      step="any"
                      placeholder="e.g., 24"
                      value={focalLength}
                      onChange={handleInputChange(setFocalLength)}
                      className={errors.focalLength ? "border-red-500" : ""}
                    />
                    {errors.focalLength ? (
                      <p className="text-xs text-red-500">{errors.focalLength}</p>
                    ) : (
                      <p className="text-xs text-muted-foreground">
                        Can be calculated from FOV if sensor size is known
                      </p>
                    )}
                  </div>
                </CardContent>
              </Card>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
