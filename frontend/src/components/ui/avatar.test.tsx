import { describe, expect, it } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { Avatar } from "./avatar";

describe("Avatar", () => {
  it("renders initials when src missing", () => {
    render(<Avatar fallback="ab" />);
    expect(screen.getByText("AB")).toBeInTheDocument();
  });

  it("renders image when src provided", () => {
    render(<Avatar src="https://x.test/a.png" alt="user" />);
    const img = screen.getByAltText("user") as HTMLImageElement;
    expect(img.src).toBe("https://x.test/a.png");
  });

  it("falls back to initials on image error", () => {
    render(<Avatar src="https://x.test/broken.png" alt="me" fallback="zz" />);
    const img = screen.getByAltText("me");
    fireEvent.error(img);
    expect(screen.getByText("ZZ")).toBeInTheDocument();
  });

  it("opens lightbox when previewable avatar is clicked", () => {
    render(
      <Avatar src="https://x.test/a.png" alt="user" previewable />,
    );
    expect(screen.queryByTestId("image-lightbox")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /点击查看大图/ }));
    expect(screen.getByTestId("image-lightbox")).toBeInTheDocument();
    expect(screen.getByTestId("image-lightbox-img")).toHaveAttribute(
      "src",
      "https://x.test/a.png",
    );
  });

  it("closes lightbox on backdrop click", () => {
    render(<Avatar src="https://x.test/a.png" alt="user" previewable />);
    fireEvent.click(screen.getByRole("button", { name: /点击查看大图/ }));
    fireEvent.click(screen.getByTestId("image-lightbox"));
    expect(screen.queryByTestId("image-lightbox")).not.toBeInTheDocument();
  });
});
