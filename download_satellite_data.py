import argparse
import pystac_client
import rioxarray
import planetary_computer
import json
import os
from PIL import Image
import io

def download_satellite_data(bbox, datetime, output_dir, max_items):
    """
    Downloads satellite data and metadata.

    Args:
        bbox (list): Bounding box [min_lon, min_lat, max_lon, max_lat].
        datetime (str): Date range 'YYYY-MM-DD/YYYY-MM-DD'.
        output_dir (str): Directory to save the data.
        max_items (int): Maximum number of items to download.
    """
    # Connect to the Planetary Computer STAC catalog
    catalog = pystac_client.Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )

    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=bbox,
        datetime=datetime,
        query={"eo:cloud_cover": {"lt": 10}},
    )

    items = search.get_all_items()
    print(f"Found {len(items)} items")

    if not items:
        print("No items found for the given criteria.")
        return

    # Limit the number of items to download
    items_to_download = items[:max_items]

    for item in items_to_download:
        print(f"Processing item: {item.id}")

        # Get the true color image asset
        asset = item.assets["visual"]

        # Open the asset with rioxarray
        rds = rioxarray.open_rasterio(asset.href)
        
        # Reorder the bands to RGB if they are not already
        if rds.rio.count > 3:
            rds = rds.isel(band=[0, 1, 2])

        # --- Save the image ---
        image_filename = f"{item.id}.tif"
        image_path = os.path.join(output_dir, image_filename)
        rds.rio.to_raster(image_path, driver="GTiff")
        print(f"Image saved to {image_path}")

        # --- Create and save the metadata file ---
        center_lon, center_lat = item.geometry['coordinates'][0][0]

        georeference_params = {
            "imageSource": "satellite",
            "latitude": center_lat,
            "longitude": center_lon,
            "heading": 0, # Sentinel-2 images are north-up in their UTM projection
            "gsd": item.properties.get("gsd")
        }

        metadata_filename = f"{item.id}.json"
        metadata_path = os.path.join(output_dir, metadata_filename)
        with open(metadata_path, "w") as f:
            json.dump(georeference_params, f, indent=4)
        print(f"Metadata saved to {metadata_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download satellite data.")
    parser.add_argument(
        "--bbox",
        type=str,
        required=True,
        help="Bounding box in the format 'min_lon,min_lat,max_lon,max_lat'",
    )
    parser.add_argument(
        "--datetime",
        type=str,
        required=True,
        help="Date range in the format 'YYYY-MM-DD/YYYY-MM-DD'",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        required=True,
        help="The directory where the data will be saved.",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=5,
        help="The maximum number of items to download.",
    )

    args = parser.parse_args()

    # Parse bounding box
    bbox = [float(coord) for coord in args.bbox.split(",")]

    download_satellite_data(bbox, args.datetime, args.output_dir, args.max_items)