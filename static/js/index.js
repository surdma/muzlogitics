

document.addEventListener("alpine:init", () => {
    Alpine.data("shipmentMode", () => ({
      shipmentModes: [
        { name: "Sea", link: "sea", image: "https://www.cevalogistics.com/_ipx/f_jpeg&s_5120x5840/images-spx/ratio_088_x_large_picture/Logistics-16_9.large_.medium_quality.jpg" },
        { name: "Air", link: "air", image: "https://www.ronishlogistics.com/wp-content/uploads/2023/09/Airfreight-delivery-services.jpg"  },
        { name: "Land", link: "land", image: "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcR_229PI7J5pmbwM_lA5kQrBtewY_8uW39n6w&s"  },
   
      ]
    }));

    Alpine.data("serviceReason", () => ({
      serviceReasons: [
        { title: "Fast Delivery", description: "Drone can fly direclty to the delivery spot, avoiding tracffic and delays. this means your package get delivered much faster than with regular delivery services.", image: "https://www.cevalogistics.com/_ipx/f_jpeg&s_5120x5840/images-spx/ratio_088_x_large_picture/Logistics-16_9.large_.medium_quality.jpg" },
        { title: "Affordable Prices", description: "Drone can fly direclty to the delivery spot, avoiding tracffic and delays. this means your package get delivered much faster than with regular delivery services.", image: "https://www.ronishlogistics.com/wp-content/uploads/2023/09/Airfreight-delivery-services.jpg"  },
        { title: "User Centered", description: "Drone can fly direclty to the delivery spot, avoiding tracffic and delays. this means your package get delivered much faster than with regular delivery services.", image: "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcR_229PI7J5pmbwM_lA5kQrBtewY_8uW39n6w&s"  },
   
      ]
    }));
  });
  