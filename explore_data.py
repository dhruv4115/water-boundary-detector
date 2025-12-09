
import pystac_client
import rioxarray
import planetary_computer
from matplotlib import pyplot as plt

# Connect to the Planetary Computer STAC catalog
catalog = pystac_client.Client.open(
    "https://planetarycomputer.microsoft.com/api/stac/v1",
    modifier=planetary_computer.sign_inplace,
)

# Salton Sea, California
bbox = [-116.0, 33.0, -115.5, 33.5]

search = catalog.search(
    collections=["sentinel-2-l2a"],
    bbox=bbox,
    datetime="2024-01-01/2024-02-01",
    query={"eo:cloud_cover": {"lt": 10}},
)

items = search.get_all_items()
print(f"Found {len(items)} items")

if not items:
    print("No items found for the given criteria.")
else:
    item = items[0]
    print(f"Using item: {item.id}")

    # Get the true color image asset
    asset = item.assets["visual"]

    # Open the asset with rioxarray
    rds = rioxarray.open_rasterio(asset.href)

    # Reorder the bands to RGB if they are not already
    if rds.rio.count > 3:
        rds = rds.isel(band=[0, 1, 2])

    # Save the image as a GeoTIFF
    output_path = "satellite_image.tif"
    rds.rio.to_raster(output_path, driver="GTiff")

    print(f"Image saved to {output_path}")

    # Optional: Display the image
    rds.plot.imshow(robust=True)
    plt.show()
