"""List a page of studies for one configuration."""

import os

import dicehub


def main() -> None:
    with dicehub.Client(api_key=os.environ["DICEHUB_API_KEY"]) as client:
        page = client.studies.list(config_id=os.environ["DICEHUB_CONFIG_ID"])
        print(page.model_dump_json())


if __name__ == "__main__":
    main()
