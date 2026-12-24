/**
 * Maps real dataset dishes and restaurant cuisines to optimized local food photography.
 */

export const CUISINE_CATEGORIES = [
  { name: "South Indian", image: "/images/food/dosa.jpg", tag: "Crispy & Fresh" },
  { name: "Biryani", image: "/images/food/biryani.jpg", tag: "Aromatic" },
  { name: "North Indian", image: "/images/food/paneer.jpg", tag: "Rich & Creamy" },
  { name: "Chinese", image: "/images/food/chinese.jpg", tag: "Wok & Momos" },
  { name: "Street Food", image: "/images/food/street-food.jpg", tag: "Tangy Chaat" },
  { name: "Healthy", image: "/images/food/healthy.jpg", tag: "Light Bowls" },
  { name: "Desserts", image: "/images/food/desserts.jpg", tag: "Sweet Treats" },
  { name: "Seafood", image: "/images/food/seafood.jpg", tag: "Coastal Spice" },
] as const;

export function getFoodImage(name?: string | null, cuisine?: string | null): string {
  const text = `${name || ""} ${cuisine || ""}`.toLowerCase();

  if (text.includes("biryani") || text.includes("pulao") || text.includes("rice")) {
    return "/images/food/biryani.jpg";
  }
  if (
    text.includes("dosa") ||
    text.includes("idli") ||
    text.includes("vada") ||
    text.includes("upma") ||
    text.includes("uttapam") ||
    text.includes("south indian")
  ) {
    return "/images/food/dosa.jpg";
  }
  if (
    text.includes("paneer") ||
    text.includes("butter") ||
    text.includes("naan") ||
    text.includes("roti") ||
    text.includes("dal") ||
    text.includes("north indian") ||
    text.includes("thali") ||
    text.includes("chicken") ||
    text.includes("curry")
  ) {
    if (text.includes("prawn") || text.includes("fish") || text.includes("seafood") || text.includes("crab")) {
      return "/images/food/seafood.jpg";
    }
    return "/images/food/paneer.jpg";
  }
  if (
    text.includes("chinese") ||
    text.includes("momo") ||
    text.includes("noodle") ||
    text.includes("manchurian") ||
    text.includes("fried rice")
  ) {
    return "/images/food/chinese.jpg";
  }
  if (
    text.includes("chaat") ||
    text.includes("samosa") ||
    text.includes("pav") ||
    text.includes("street") ||
    text.includes("pakora")
  ) {
    return "/images/food/street-food.jpg";
  }
  if (text.includes("salad") || text.includes("healthy") || text.includes("bowl") || text.includes("soup")) {
    return "/images/food/healthy.jpg";
  }
  if (
    text.includes("dessert") ||
    text.includes("sweet") ||
    text.includes("jamun") ||
    text.includes("halwa") ||
    text.includes("kheer") ||
    text.includes("ice cream") ||
    text.includes("cake")
  ) {
    return "/images/food/desserts.jpg";
  }
  if (text.includes("prawn") || text.includes("fish") || text.includes("seafood")) {
    return "/images/food/seafood.jpg";
  }

  return "/images/food/hero-feast.jpg";
}
